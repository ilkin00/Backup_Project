#!/usr/bin/env python3
"""
Arch Linux Turbo Backup & Restore System - Memory Optimized
"""

import os
import hashlib
import threading
import multiprocessing
from concurrent.futures import ThreadPoolExecutor
import subprocess
import time
from pathlib import Path
import pickle
import queue
from datetime import datetime
import zlib
import gc
import sys
import json
import argparse

try:
    import psutil
    import lz4.frame
except ImportError:
    print("📦 Installing required packages...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "psutil", "lz4"])
    import psutil
    import lz4.frame

class TurboBackupSystem:
    def __init__(self, backup_dir="/backups", worker_count=None, max_memory_gb=2):
        self.backup_dir = Path(backup_dir)
        self.worker_count = worker_count or min(multiprocessing.cpu_count(), 4)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.max_memory_bytes = max_memory_gb * 1024 * 1024 * 1024
        
        # Statistics
        self.stats = {
            'total_files': 0,
            'processed_files': 0,
            'total_size': 0,
            'compressed_size': 0,
            'start_time': 0,
            'end_time': 0
        }
        
        # Batch processing
        self.batch_size = 500
        self.hash_file = self.backup_dir / "backup_hashes.json"
        
    def _memory_check(self):
        """Check memory usage and cleanup if needed"""
        try:
            process = psutil.Process()
            memory_usage = process.memory_info().rss
            
            if memory_usage > self.max_memory_bytes * 0.8:
                print(f"⚠️  High memory: {memory_usage / (1024**3):.2f}GB - Cleaning...")
                gc.collect()
                time.sleep(0.5)
                
            return memory_usage
        except:
            return 0

    def _fast_compression_light(self, file_path):
        """Compression with less memory usage"""
        try:
            # Skip large files (over 50MB)
            file_size = os.path.getsize(file_path)
            if file_size > 50 * 1024 * 1024:
                print(f"⏭️  Large file skipped: {file_path} ({file_size / (1024**2):.1f}MB)")
                return None
            
            hash_value = hashlib.blake2b()
            
            with open(file_path, 'rb') as f:
                try:
                    # Try LZ4 first
                    raw_data = f.read()
                    compressed_data = lz4.frame.compress(raw_data)
                    hash_value.update(raw_data)
                    method = 'lz4'
                except:
                    # Fallback to zlib
                    f.seek(0)
                    raw_data = f.read()
                    compressed_data = zlib.compress(raw_data, level=1)
                    hash_value.update(raw_data)
                    method = 'zlib'
            
            file_hash = hash_value.hexdigest()
            
            # Save hash to file
            self._save_hash_to_file(file_path, file_hash, file_size)
            
            return {
                'path': file_path,
                'original_size': file_size,
                'compressed_size': len(compressed_data),
                'compressed_data': compressed_data,
                'hash': file_hash,
                'compression_ratio': len(compressed_data) / file_size if file_size else 0,
                'method': method
            }
        except (IOError, OSError, PermissionError, MemoryError) as e:
            print(f"❌ Compression error {file_path}: {e}")
            return None

    def _save_hash_to_file(self, file_path, file_hash, file_size):
        """Save file hash to JSON file"""
        try:
            hash_data = {}
            if self.hash_file.exists():
                with open(self.hash_file, 'r') as f:
                    hash_data = json.load(f)
            
            hash_data[file_path] = {
                'hash': file_hash,
                'size': file_size,
                'timestamp': datetime.now().isoformat()
            }
            
            with open(self.hash_file, 'w') as f:
                json.dump(hash_data, f, indent=2)
                
        except Exception as e:
            print(f"⚠️  Could not save hash for {file_path}: {e}")

    def _skip_directory(self, dir_name):
        """System directories to skip"""
        skip_list = {
            'proc', 'sys', 'dev', 'tmp', 'run', 'mnt', 'media',
            'var/tmp', 'var/cache', '.cache', 'tmpfs', 'lost+found',
            'snap', 'docker', 'node_modules', '.git', '__pycache__',
            '.local', '.vscode', '.idea', 'cache', 'Cache', 'Trash',
            'trash', '.trash', '.gradle', '.npm', '.yarn'
        }
        return dir_name in skip_list

    def _skip_file(self, file_name):
        """File types to skip"""
        skip_extensions = {
            '.iso', '.img', '.mp4', '.avi', '.mkv', '.zip', '.rar',
            '.7z', '.tar', '.gz', '.deb', '.rpm', '.pdf', '.doc',
            '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.msi',
            '.exe', '.dll', '.so', '.o', '.bin', '.jar', '.war',
            '.egg', '.whl', '.pyc', '.pyo', '.pyd', '.db', '.sqlite',
            '.sqlite3', '.mdb', '.accdb', '.log', '.tlog', '.dmp'
        }
        
        large_file_patterns = {
            'core.', 'dump.', 'swapfile', 'paging', 'hiberfil'
        }
        
        return (any(file_name.endswith(ext) for ext in skip_extensions) or
                any(pattern in file_name for pattern in large_file_patterns))

    def fast_file_scan(self, start_path="/"):
        """Memory-friendly file scanning"""
        print("📁 Scanning file system (memory optimized)...")
        file_list = []
        lock = threading.Lock()
        processed_count = 0
        
        def recursive_scan(path):
            nonlocal processed_count
            try:
                with os.scandir(path) as entries:
                    for entry in entries:
                        if processed_count % 1000 == 0:
                            self._memory_check()
                        
                        try:
                            if entry.is_symlink():
                                continue
                                
                            if entry.is_file():
                                if not self._skip_file(entry.name):
                                    try:
                                        if entry.stat().st_size < 50 * 1024 * 1024:
                                            with lock:
                                                file_list.append(entry.path)
                                                processed_count += 1
                                    except OSError:
                                        pass
                            elif entry.is_dir():
                                if not self._skip_directory(entry.name):
                                    recursive_scan(entry.path)
                        except (OSError, PermissionError):
                            continue
            except (PermissionError, OSError):
                pass
        
        recursive_scan(start_path)
        print(f"📋 {len(file_list)} files found (under 50MB)")
        return file_list

    def batch_backup(self, file_list):
        """Backup in batches"""
        print("🚀 Starting batch backup...")
        
        total_batches = (len(file_list) + self.batch_size - 1) // self.batch_size
        all_results = []
        
        for batch_num in range(total_batches):
            start_idx = batch_num * self.batch_size
            end_idx = min((batch_num + 1) * self.batch_size, len(file_list))
            batch_files = file_list[start_idx:end_idx]
            
            print(f"🔄 Processing batch {batch_num + 1}/{total_batches} ({len(batch_files)} files)")
            
            batch_result = self._process_batch(batch_files, batch_num)
            all_results.extend(batch_result)
            
            gc.collect()
            self._memory_check()
            
            processed = len(all_results)
            print(f"📊 Total processed: {processed}/{len(file_list)}")
        
        return all_results

    def _process_batch(self, file_list, batch_num):
        """Process a single batch"""
        work_queue = queue.Queue()
        result_list = []
        lock = threading.Lock()
        
        processed_files = 0
        total_size = 0
        compressed_size = 0
        
        for file_path in file_list:
            work_queue.put(file_path)
        
        def worker_thread():
            nonlocal processed_files, total_size, compressed_size
            
            while True:
                try:
                    file_path = work_queue.get_nowait()
                except queue.Empty:
                    break
                
                try:
                    if processed_files % 100 == 0:
                        self._memory_check()
                    
                    result = self._fast_compression_light(file_path)
                    
                    if result:
                        with lock:
                            result_list.append(result)
                            processed_files += 1
                            total_size += result['original_size']
                            compressed_size += result['compressed_size']
                        
                        if processed_files % 50 == 0:
                            print(f"📦 Batch {batch_num + 1}: {processed_files}/{len(file_list)}")
                            
                except Exception as e:
                    print(f"❌ Error: {file_path} - {e}")
                finally:
                    work_queue.task_done()
        
        thread_count = min(self.worker_count, len(file_list), 2)
        threads = []
        
        for i in range(thread_count):
            t = threading.Thread(target=worker_thread)
            t.daemon = True
            t.start()
            threads.append(t)
        
        for t in threads:
            t.join()
        
        self.stats['processed_files'] += processed_files
        self.stats['total_size'] += total_size
        self.stats['compressed_size'] += compressed_size
        
        return result_list

    def _collect_system_info(self):
        """Collect system information"""
        try:
            os_info = "Unknown"
            if os.path.exists('/etc/os-release'):
                with open('/etc/os-release', 'r') as f:
                    os_info = f.read()
            
            kernel = subprocess.run(['uname', '-r'], capture_output=True, text=True).stdout.strip()
            
            memory = psutil.virtual_memory()
            memory_info = f"Total: {memory.total / (1024**3):.1f}GB, Used: {memory.percent}%"
            
            return {
                'os_info': os_info,
                'kernel': kernel,
                'memory': memory_info,
                'hostname': os.uname().nodename,
                'timestamp': datetime.now().isoformat(),
                'python_version': f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            }
        except Exception as e:
            return {'error': f'Could not collect system info: {e}'}

    def save_backup(self, backup_data, metadata, filename=None):
        """Save backup data to file"""
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"turbo_backup_{timestamp}.tbp"
        
        backup_path = self.backup_dir / filename
        
        print(f"💾 Saving backup: {backup_path}")
        
        try:
            with open(backup_path, 'wb') as f:
                f.write(b'TURBO_BACKUP_v2.0')
                
                metadata_bytes = pickle.dumps(metadata)
                f.write(len(metadata_bytes).to_bytes(8, 'big'))
                f.write(metadata_bytes)
                
                for i, item in enumerate(backup_data):
                    if i % 1000 == 0:
                        gc.collect()
                    
                    item_bytes = pickle.dumps(item)
                    f.write(len(item_bytes).to_bytes(8, 'big'))
                    f.write(item_bytes)
            
            file_size = backup_path.stat().st_size
            print(f"✅ Backup successfully saved: {backup_path}")
            print(f"💿 Backup file size: {file_size / (1024**3):.2f} GB")
            
            # Print hash file info
            if self.hash_file.exists():
                hash_size = self.hash_file.stat().st_size
                print(f"🔐 Hash file created: {self.hash_file} ({hash_size / 1024:.1f} KB)")
            
            return backup_path
            
        except Exception as e:
            print(f"❌ Backup save error: {e}")
            return None

    def show_statistics(self):
        """Show detailed statistics"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        print("\n" + "="*50)
        print("📊 BACKUP STATISTICS")
        print("="*50)
        print(f"⏱️  Total Time: {duration:.2f} seconds ({duration/60:.2f} minutes)")
        print(f"📁 Total Files: {self.stats['total_files']}")
        print(f"✅ Processed Files: {self.stats['processed_files']}")
        print(f"💾 Total Size: {self.stats['total_size'] / (1024**3):.2f} GB")
        print(f"🗜️  Compressed: {self.stats['compressed_size'] / (1024**3):.2f} GB")
        
        if self.stats['total_size'] > 0:
            compression_ratio = (self.stats['compressed_size'] / self.stats['total_size']) * 100
            print(f"📈 Compression Ratio: {compression_ratio:.1f}%")
            print(f"🚀 Processing Speed: {self.stats['total_size'] / (1024**2) / duration:.2f} MB/s")

    def create_backup(self, source_path="/", backup_name=None):
        """Main backup function"""
        print("🚀 Arch Linux Turbo Backup Starting (Memory Optimized)...")
        print("="*60)
        
        start_memory = psutil.Process().memory_info().rss
        print(f"🏁 Starting memory: {start_memory / (1024**3):.2f} GB")
        
        self.stats['start_time'] = time.time()
        
        try:
            file_list = self.fast_file_scan(source_path)
            self.stats['total_files'] = len(file_list)
            
            if not file_list:
                print("❌ No files found to backup!")
                return False
            
            backup_data = self.batch_backup(file_list)
            
            if not backup_data:
                print("❌ Could not create backup data!")
                return False
            
            metadata = {
                'system_info': self._collect_system_info(),
                'statistics': self.stats.copy(),
                'backup_time': datetime.now().isoformat(),
                'file_count': len(backup_data),
                'total_size': self.stats['total_size']
            }
            
            backup_file = self.save_backup(backup_data, metadata, backup_name)
            
            self.stats['end_time'] = time.time()
            
            self.show_statistics()
            
            end_memory = psutil.Process().memory_info().rss
            print(f"🏁 Ending memory: {end_memory / (1024**3):.2f} GB")
            print(f"📈 Memory increase: {(end_memory - start_memory) / (1024**3):.2f} GB")
            
            return backup_file is not None
            
        except Exception as e:
            print(f"❌ Backup error: {e}")
            import traceback
            traceback.print_exc()
            return False

    # RESTORE FUNCTIONALITY
    def list_backups(self):
        """List all available backups"""
        print("📂 Available backups:")
        backups = list(self.backup_dir.glob("*.tbp"))
        if not backups:
            print("❌ No backups found!")
            return []
        
        for i, backup in enumerate(backups):
            size = backup.stat().st_size / (1024**3)
            print(f"{i+1}. {backup.name} ({size:.2f} GB)")
        
        return backups

    def restore_backup(self, backup_file, restore_path="/", verify_hashes=True):
        """Restore backup to system"""
        print(f"🔄 Restoring backup: {backup_file}")
        print(f"🎯 Restore path: {restore_path}")
        
        if not os.path.exists(backup_file):
            print(f"❌ Backup file not found: {backup_file}")
            return False
        
        try:
            with open(backup_file, 'rb') as f:
                # Read header
                header = f.read(15)
                if header != b'TURBO_BACKUP_v2.0':
                    print("❌ Invalid backup file format!")
                    return False
                
                # Read metadata
                metadata_size = int.from_bytes(f.read(8), 'big')
                metadata = pickle.loads(f.read(metadata_size))
                
                print(f"📊 Backup info: {metadata['file_count']} files, "
                      f"{metadata['total_size'] / (1024**3):.2f} GB")
                print(f"📅 Backup date: {metadata['backup_time']}")
                
                # Read and restore files
                restored_count = 0
                failed_count = 0
                
                while True:
                    try:
                        item_size_bytes = f.read(8)
                        if not item_size_bytes:
                            break
                            
                        item_size = int.from_bytes(item_size_bytes, 'big')
                        item_data = f.read(item_size)
                        
                        if not item_data:
                            break
                            
                        file_info = pickle.loads(item_data)
                        success = self._restore_single_file(file_info, restore_path, verify_hashes)
                        
                        if success:
                            restored_count += 1
                        else:
                            failed_count += 1
                        
                        if restored_count % 100 == 0:
                            print(f"📦 Restored: {restored_count} files...")
                            
                    except EOFError:
                        break
                
                print(f"\n✅ Restore completed: {restored_count} files restored, {failed_count} failed")
                return True
                
        except Exception as e:
            print(f"❌ Restore error: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _restore_single_file(self, file_info, restore_path, verify_hashes=True):
        """Restore a single file"""
        try:
            # Decompress data
            if file_info['method'] == 'lz4':
                file_data = lz4.frame.decompress(file_info['compressed_data'])
            else:
                file_data = zlib.decompress(file_info['compressed_data'])
            
            # Verify hash if requested
            if verify_hashes:
                file_hash = hashlib.blake2b(file_data).hexdigest()
                if file_hash != file_info['hash']:
                    print(f"❌ Hash mismatch for {file_info['path']}")
                    return False
            
            # Create target path
            original_path = Path(file_info['path'])
            if restore_path != "/":
                target_path = Path(restore_path) / original_path.relative_to(original_path.anchor)
            else:
                target_path = original_path
            
            # Create directory if needed
            target_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write file
            with open(target_path, 'wb') as f:
                f.write(file_data)
            
            # Restore permissions (basic)
            os.chmod(target_path, 0o644)
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to restore {file_info['path']}: {e}")
            return False

def main():
    """Main function with command line interface"""
    parser = argparse.ArgumentParser(description='Arch Linux Turbo Backup & Restore System')
    
    # Backup arguments
    parser.add_argument('--source', default="/home", help='Source directory to backup (default: /home)')
    parser.add_argument('--target', default="/backups", help='Backup directory (default: /backups)')
    parser.add_argument('--workers', type=int, default=2, help='Worker thread count (default: 2)')
    parser.add_argument('--name', help='Custom backup filename')
    parser.add_argument('--memory', type=int, default=2, help='Max memory usage in GB (default: 2)')
    
    # Restore arguments
    parser.add_argument('--restore', help='Restore from specific backup file')
    parser.add_argument('--restore-path', default="/", help='Restore target path (default: /)')
    parser.add_argument('--list', action='store_true', help='List available backups')
    parser.add_argument('--no-verify', action='store_true', help='Skip hash verification during restore')
    
    args = parser.parse_args()
    
    print("🐧 Arch Linux Turbo Backup & Restore System")
    print("💾 Memory Optimized Version")
    print("="*50)
    
    backup_system = TurboBackupSystem(
        backup_dir=args.target,
        worker_count=args.workers,
        max_memory_gb=args.memory
    )
    
    if args.list:
        backup_system.list_backups()
        return
    
    if args.restore:
        success = backup_system.restore_backup(
            backup_file=args.restore,
            restore_path=args.restore_path,
            verify_hashes=not args.no_verify
        )
        if success:
            print("\n🎉 Restore completed successfully!")
        else:
            print("\n💥 Restore failed!")
            sys.exit(1)
    else:
        # Create backup
        success = backup_system.create_backup(
            source_path=args.source,
            backup_name=args.name
        )
        
        if success:
            print("\n🎉 Backup completed successfully!")
        else:
            print("\n💥 Backup failed!")
            sys.exit(1)

if __name__ == "__main__":
    main()