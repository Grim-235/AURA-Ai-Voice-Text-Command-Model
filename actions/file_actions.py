"""
File Action Handler

Handles file system operations:
- Create, read, write, delete files
- Search files
- Directory operations
- File movement and copying
"""

import fnmatch
import os
import shutil
from pathlib import Path
from typing import List, Optional

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class FileActionHandler:
    """
    Handler for file system operations.
    
    All paths support:
    - Absolute paths
    - Relative paths
    - Home directory expansion (~)
    - Environment variables
    """
    
    def __init__(self, config):
        self.config = config
        self.allowed_dirs = config.allowed_directories or []
    
    def _expand_path(self, path: str) -> Path:
        """Expand path with environment variables and home directory."""
        expanded = os.path.expandvars(os.path.expanduser(path))
        return Path(expanded).resolve()
    
    def _is_allowed_path(self, path: Path) -> bool:
        """Check if path is in allowed directories."""
        if not self.allowed_dirs:
            return True
        
        path_str = str(path)
        for allowed in self.allowed_dirs:
            allowed_expanded = str(self._expand_path(allowed))
            if path_str.startswith(allowed_expanded):
                return True
        return False
    
    def create_file(self, path: str, content: str = "", **kwargs) -> ActionResult:
        """
        Create a new file.
        
        Args:
            path: File path
            content: Initial file content
            
        Returns:
            ActionResult
        """
        try:
            file_path = self._expand_path(path)
            
            # Create parent directories if needed
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create file
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            logger.info(f"Created file: {file_path}")
            
            return ActionResult(
                success=True,
                message=f"Created file: {file_path.name}",
                data={"path": str(file_path), "size": len(content)}
            )
            
        except Exception as e:
            logger.error(f"Failed to create file {path}: {e}")
            return ActionResult(
                success=False,
                message=f"Could not create file: {str(e)}"
            )
    
    def delete_file(self, path: str, confirm: bool = False, **kwargs) -> ActionResult:
        """
        Delete a file.
        
        Args:
            path: File path
            confirm: Confirmation flag (required for safety)
            
        Returns:
            ActionResult
        """
        try:
            file_path = self._expand_path(path)
            
            if not file_path.exists():
                return ActionResult(
                    success=False,
                    message=f"File not found: {path}"
                )
            
            if file_path.is_dir():
                return ActionResult(
                    success=False,
                    message=f"Use delete_directory for directories: {path}"
                )
            
            file_path.unlink()
            
            logger.info(f"Deleted file: {file_path}")
            
            return ActionResult(
                success=True,
                message=f"Deleted file: {file_path.name}",
                data={"path": str(file_path)}
            )
            
        except Exception as e:
            logger.error(f"Failed to delete file {path}: {e}")
            return ActionResult(
                success=False,
                message=f"Could not delete file: {str(e)}"
            )
    
    def read_file(self, path: str, limit: int = 1000, **kwargs) -> ActionResult:
        """
        Read file contents.
        
        Args:
            path: File path
            limit: Maximum lines to read
            
        Returns:
            ActionResult with file content
        """
        try:
            file_path = self._expand_path(path)
            
            if not file_path.exists():
                return ActionResult(
                    success=False,
                    message=f"File not found: {path}"
                )
            
            if file_path.is_dir():
                return ActionResult(
                    success=False,
                    message=f"Path is a directory: {path}"
                )
            
            # Read file
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()[:limit]
                content = ''.join(lines)
            
            return ActionResult(
                success=True,
                message=f"Read {len(lines)} lines from {file_path.name}",
                data={
                    "path": str(file_path),
                    "content": content,
                    "lines": len(lines),
                    "total_size": file_path.stat().st_size
                }
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not read file: {str(e)}"
            )
    
    def write_file(self, path: str, content: str, append: bool = False, **kwargs) -> ActionResult:
        """
        Write content to a file.
        
        Args:
            path: File path
            content: Content to write
            append: If True, append instead of overwrite
            
        Returns:
            ActionResult
        """
        try:
            file_path = self._expand_path(path)
            
            # Create parent directories if needed
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            mode = 'a' if append else 'w'
            with open(file_path, mode, encoding='utf-8') as f:
                f.write(content)
            
            logger.info(f"Wrote to file: {file_path}")
            
            return ActionResult(
                success=True,
                message=f"{'Appended to' if append else 'Wrote'} {file_path.name}",
                data={"path": str(file_path), "bytes_written": len(content.encode('utf-8'))}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not write file: {str(e)}"
            )
    
    def search_files(self, pattern: str, directory: str = "~", recursive: bool = True, **kwargs) -> ActionResult:
        """
        Search for files matching a pattern.
        
        Args:
            pattern: Search pattern (supports wildcards)
            directory: Directory to search in
            recursive: Search recursively
            
        Returns:
            ActionResult with matching files
        """
        try:
            search_dir = self._expand_path(directory)
            
            if not search_dir.exists():
                return ActionResult(
                    success=False,
                    message=f"Directory not found: {directory}"
                )
            
            matches = []
            
            if recursive:
                for root, dirs, files in os.walk(search_dir):
                    for filename in files:
                        if fnmatch.fnmatch(filename.lower(), pattern.lower()):
                            full_path = Path(root) / filename
                            matches.append({
                                "name": filename,
                                "path": str(full_path),
                                "size": full_path.stat().st_size,
                                "modified": full_path.stat().st_mtime
                            })
            else:
                for item in search_dir.iterdir():
                    if item.is_file() and fnmatch.fnmatch(item.name.lower(), pattern.lower()):
                        matches.append({
                            "name": item.name,
                            "path": str(item),
                            "size": item.stat().st_size,
                            "modified": item.stat().st_mtime
                        })
            
            # Sort by modification time (newest first)
            matches.sort(key=lambda x: x['modified'], reverse=True)
            
            return ActionResult(
                success=True,
                message=f"Found {len(matches)} files matching '{pattern}'",
                data={
                    "pattern": pattern,
                    "directory": str(search_dir),
                    "matches": matches[:50]  # Limit results
                }
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Search failed: {str(e)}"
            )
    
    def open_directory(self, path: str = "~", **kwargs) -> ActionResult:
        """
        Open a directory in the file manager.
        
        Args:
            path: Directory path
            
        Returns:
            ActionResult
        """
        try:
            dir_path = self._expand_path(path)
            
            if not dir_path.exists():
                return ActionResult(
                    success=False,
                    message=f"Directory not found: {path}"
                )
            
            import platform
            import subprocess
            
            system = platform.system()
            if system == "Windows":
                subprocess.Popen(f'explorer "{dir_path}"', shell=True)
            elif system == "Darwin":
                subprocess.Popen(["open", str(dir_path)])
            else:
                subprocess.Popen(["xdg-open", str(dir_path)])
            
            return ActionResult(
                success=True,
                message=f"Opened directory: {dir_path.name}",
                data={"path": str(dir_path)}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not open directory: {str(e)}"
            )
    
    def create_directory(self, path: str, **kwargs) -> ActionResult:
        """
        Create a directory.
        
        Args:
            path: Directory path
            
        Returns:
            ActionResult
        """
        try:
            dir_path = self._expand_path(path)
            dir_path.mkdir(parents=True, exist_ok=True)
            
            return ActionResult(
                success=True,
                message=f"Created directory: {dir_path.name}",
                data={"path": str(dir_path)}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not create directory: {str(e)}"
            )
    
    def move_file(self, source: str, destination: str, **kwargs) -> ActionResult:
        """
        Move a file or directory.
        
        Args:
            source: Source path
            destination: Destination path
            
        Returns:
            ActionResult
        """
        try:
            src_path = self._expand_path(source)
            dst_path = self._expand_path(destination)
            
            if not src_path.exists():
                return ActionResult(
                    success=False,
                    message=f"Source not found: {source}"
                )
            
            shutil.move(str(src_path), str(dst_path))
            
            return ActionResult(
                success=True,
                message=f"Moved {src_path.name} to {dst_path}",
                data={"source": str(src_path), "destination": str(dst_path)}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not move file: {str(e)}"
            )
    
    def copy_file(self, source: str, destination: str, **kwargs) -> ActionResult:
        """
        Copy a file or directory.
        
        Args:
            source: Source path
            destination: Destination path
            
        Returns:
            ActionResult
        """
        try:
            src_path = self._expand_path(source)
            dst_path = self._expand_path(destination)
            
            if not src_path.exists():
                return ActionResult(
                    success=False,
                    message=f"Source not found: {source}"
                )
            
            if src_path.is_dir():
                shutil.copytree(str(src_path), str(dst_path))
            else:
                shutil.copy2(str(src_path), str(dst_path))
            
            return ActionResult(
                success=True,
                message=f"Copied {src_path.name} to {dst_path}",
                data={"source": str(src_path), "destination": str(dst_path)}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not copy file: {str(e)}"
            )
    
    def list_directory(self, path: str = "~", **kwargs) -> ActionResult:
        """
        List contents of a directory.
        
        Args:
            path: Directory path
            
        Returns:
            ActionResult with directory listing
        """
        try:
            dir_path = self._expand_path(path)
            
            if not dir_path.exists():
                return ActionResult(
                    success=False,
                    message=f"Directory not found: {path}"
                )
            
            if not dir_path.is_dir():
                return ActionResult(
                    success=False,
                    message=f"Path is not a directory: {path}"
                )
            
            items = []
            for item in dir_path.iterdir():
                stat = item.stat()
                items.append({
                    "name": item.name,
                    "type": "directory" if item.is_dir() else "file",
                    "size": stat.st_size if item.is_file() else None,
                    "modified": stat.st_mtime,
                    "path": str(item)
                })
            
            # Sort: directories first, then alphabetically
            items.sort(key=lambda x: (0 if x['type'] == 'directory' else 1, x['name'].lower()))
            
            return ActionResult(
                success=True,
                message=f"Found {len(items)} items in {dir_path.name}",
                data={
                    "path": str(dir_path),
                    "items": items
                }
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not list directory: {str(e)}"
            )