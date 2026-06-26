#!/usr/bin/env python3
"""
kwall - A fast KDE Plasma wallpaper changer command-line tool.
License: MIT

"""

import argparse
import os
import sys
import random
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
import time
import json
import base64

# Automatically switch to the local virtual environment if it exists
SCRIPT_DIR = Path(__file__).resolve().parent
VENV_PYTHON = SCRIPT_DIR / "venv" / "bin" / "python"

if VENV_PYTHON.exists() and sys.executable != str(VENV_PYTHON):
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON)] + sys.argv)

try:
    # pyrefly: ignore [missing-import]
    from PIL import Image, ImageFilter
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False

# Supported image extensions
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
CACHE_DIR = Path.home() / ".cache" / "cachy-wall"
MAX_CACHED_IMAGES = 10

def get_screen_resolution() -> tuple:
    """Attempts to dynamically fetch screen resolution via kscreen-doctor."""
    try:
        result = subprocess.run(["kscreen-doctor", "-o"], stdout=subprocess.PIPE, text=True, check=True)
        for line in result.stdout.split('\n'):
            if "Geometry:" in line:
                parts = line.strip().split()
                if len(parts) >= 3 and 'x' in parts[2]:
                    w, h = parts[2].split('x')
                    return int(w), int(h)
    except Exception:
        pass
    return (1920, 1080) # Fallback

def process_image_for_screen(image_path: Path) -> Path:
    """Intelligently upscales and fits the image to the screen resolution using a blurred background canvas."""
    if not HAS_PILLOW:
        print("[WARNING] Pillow library not found. Run 'pip install Pillow' for auto-fitting. Skipping auto-fit processing.", file=sys.stderr)
        return image_path
        
    try:
        screen_w, screen_h = get_screen_resolution()
        screen_ratio = screen_w / screen_h
        
        with Image.open(image_path) as img:
            img_w, img_h = img.size
            img_ratio = img_w / img_h
            
            # If the image exactly matches the screen resolution, no need to process
            if img_w == screen_w and img_h == screen_h:
                return image_path
                
            print(f"[INFO] Processing image for screen ({img_w}x{img_h} -> {screen_w}x{screen_h})...")
            
            # 1. Create blurred background
            bg = img.copy()
            if img_ratio > screen_ratio:
                # Image is wider than screen -> crop width
                new_w = int(img_h * screen_ratio)
                left = (img_w - new_w) // 2
                bg = bg.crop((left, 0, left + new_w, img_h))
            else:
                # Image is taller -> crop height
                new_h = int(img_w / screen_ratio)
                top = (img_h - new_h) // 2
                bg = bg.crop((0, top, img_w, top + new_h))
                
            bg = bg.resize((screen_w, screen_h), Image.Resampling.LANCZOS)
            bg = bg.filter(ImageFilter.GaussianBlur(radius=40))
            
            # Darken the background slightly to make the foreground pop
            bg = bg.point(lambda p: p * 0.6)
            
            # 2. Resize foreground image to fit INSIDE the screen
            fg = img.copy()
            fg.thumbnail((screen_w, screen_h), Image.Resampling.LANCZOS)
            
            # 3. Paste foreground onto center of background
            fg_w, fg_h = fg.size
            offset_x = (screen_w - fg_w) // 2
            offset_y = (screen_h - fg_h) // 2
            
            bg.paste(fg, (offset_x, offset_y))
            
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            processed_path = CACHE_DIR / f"processed_{int(time.time())}.jpg"
            
            if bg.mode in ("RGBA", "P"):
                bg = bg.convert("RGB")
                
            bg.save(processed_path, quality=95)
            print(f"[SUCCESS] Auto-fit processing complete: {processed_path}")
            return processed_path
            
    except Exception as e:
        print(f"[ERROR] Failed to process image: {e}", file=sys.stderr)
        return image_path

def set_wallpaper(image_path: Path, fill_mode: str = None) -> bool:
    """Sets the wallpaper using plasma-apply-wallpaperimage."""
    if not image_path.exists():
        print(f"[ERROR] File not found: {image_path}", file=sys.stderr)
        return False
    
    if image_path.suffix.lower() not in IMAGE_EXTENSIONS:
        print(f"[WARNING] File {image_path.name} might not be a supported image.", file=sys.stderr)

    processed_image = process_image_for_screen(image_path)
    abs_path = str(processed_image.resolve())
    cmd = ["plasma-apply-wallpaperimage"]
    if fill_mode:
        cmd.extend(["-f", fill_mode])
    cmd.append(abs_path)

    print(f"[INFO] Setting wallpaper to: {abs_path}")
    try:
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        print("[SUCCESS] Wallpaper updated successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Error running plasma-apply-wallpaperimage:\n{e.stderr}", file=sys.stderr)
        # Fallback using DBus evaluateScript
        print("[INFO] Attempting D-Bus fallback...")
        return set_wallpaper_dbus(abs_path)
    except FileNotFoundError:
        print("[ERROR] plasma-apply-wallpaperimage command not found.", file=sys.stderr)
        print("[INFO] Attempting D-Bus fallback...")
        return set_wallpaper_dbus(abs_path)

def set_wallpaper_dbus(image_path_str: str) -> bool:
    """Fallback method using KDE Plasma DBus evaluateScript."""
    dbus_script = f"""
    var allDesktops = desktops();
    for (var i = 0; i < allDesktops.length; i++) {{
        var d = allDesktops[i];
        d.wallpaperPlugin = "org.kde.image";
        d.currentConfigGroup = Array("Wallpaper", "org.kde.image", "General");
        d.writeConfig("Image", "file://{image_path_str}");
    }}
    """
    
    # Try using qdbus
    try:
        subprocess.run(
            ["qdbus", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", dbus_script],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True
        )
        print("[SUCCESS] Wallpaper updated successfully (via D-Bus fallback)!")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        # Try using dbus-send as last resort
        try:
            subprocess.run(
                [
                    "dbus-send", "--session", "--dest=org.kde.plasmashell", 
                    "--type=method_call", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", 
                    f"string:{dbus_script}"
                ],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True
            )
            print("[SUCCESS] Wallpaper updated successfully (via dbus-send fallback)!")
            return True
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print("[ERROR] Failed to change wallpaper via D-Bus fallbacks.", file=sys.stderr)
            if hasattr(e, 'stderr') and e.stderr:
                print(e.stderr, file=sys.stderr)
            return False

def clean_cache():
    """Keeps the downloaded cache folder size under control."""
    if not CACHE_DIR.exists():
        return
    
    # List files in cache directory sorted by modification time (oldest first)
    files = sorted(
        [f for f in CACHE_DIR.iterdir() if f.is_file()],
        key=lambda x: x.stat().st_mtime
    )
    
    if len(files) > MAX_CACHED_IMAGES:
        to_delete = files[:len(files) - MAX_CACHED_IMAGES]
        for f in to_delete:
            try:
                f.unlink()
            except OSError:
                pass

def fetch_online(query: str = None, width: int = 1920, height: int = 1080) -> Path:
    """Downloads a high-res image from Wallhaven and returns its path."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Wallhaven is excellent for high quality wallpapers and supports random sorting
    api_url = "https://wallhaven.cc/api/v1/search?"
    params = {
        "sorting": "random"
    }
    
    if query:
        params["q"] = query
        
    api_url += urllib.parse.urlencode(params)
        
    print(f"[INFO] Fetching high-quality wallpaper metadata from: Wallhaven")
    
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    req = urllib.request.Request(api_url, headers=headers)
    
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            data = json.loads(response.read().decode('utf-8'))
            
        if not data.get("data"):
            print("[ERROR] No wallpapers found for the given query.", file=sys.stderr)
            sys.exit(1)
            
        # Select a random image from the results
        image_data = random.choice(data["data"])
        image_url = image_data["path"]
        
        # Build a safe filename
        ext = image_url.split(".")[-1]
        filename = f"wallhaven_{image_data['id']}_{int(time.time())}.{ext}"
        dest_path = CACHE_DIR / filename
        
        print(f"[INFO] Downloading image from: {image_url}")
        
        img_req = urllib.request.Request(image_url, headers=headers)
        with urllib.request.urlopen(img_req, timeout=30) as response:
            with open(dest_path, "wb") as f:
                f.write(response.read())
                
        print(f"[INFO] Image saved to cache: {dest_path}")
        clean_cache()
        return dest_path
        
    except urllib.error.URLError as e:
        print(f"[ERROR] Error downloading image: {e.reason}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError:
        print("[ERROR] Error parsing JSON response from Wallhaven.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Unexpected error downloading image: {e}", file=sys.stderr)
        sys.exit(1)

def download_direct_url(url: str) -> Path:
    """Downloads an image from a direct URL and returns its path."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Automatically decode Brave Search Proxy URLs to extract the true, high-res image
    if "imgs.search.brave.com" in url:
        try:
            parts = url.split('/')
            for i, part in enumerate(parts):
                if part.startswith('aHR0cH'): # 'https' in base64
                    # Join the rest of the parts (Brave splits the base64 string with slashes)
                    b64_string = "".join(parts[i:])
                    padding = '=' * (-len(b64_string) % 4)
                    decoded = base64.b64decode(b64_string + padding).decode('utf-8')
                    if decoded.startswith('http'):
                        print(f"[INFO] Automatically extracted high-res URL from Brave proxy: {decoded}")
                        url = decoded
                    break
        except Exception as e:
            print(f"[WARNING] Tried to decode Brave proxy URL but failed: {e}")

    # Generate a safe filename based on URL or timestamp
    ext = url.split("?")[0].split(".")[-1].lower()
    if ext not in [e.strip(".") for e in IMAGE_EXTENSIONS]:
        ext = "jpg" # fallback
        
    filename = f"direct_{int(time.time())}.{ext}"
    dest_path = CACHE_DIR / filename
    
    print(f"[INFO] Downloading image from direct URL: {url}")
    
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
    req = urllib.request.Request(url, headers=headers)
    
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            with open(dest_path, "wb") as f:
                f.write(response.read())
                
        print(f"[INFO] Image saved to cache: {dest_path}")
        clean_cache()
        return dest_path
    except urllib.error.URLError as e:
        print(f"[ERROR] Error downloading image: {e.reason}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Unexpected error downloading image: {e}", file=sys.stderr)
        sys.exit(1)

def get_random_from_dir(directory: Path, recursive: bool = False) -> Path:
    """Finds all images in the specified directory and returns a random one."""
    if not directory.exists() or not directory.is_dir():
        print(f"[ERROR] Directory does not exist: {directory}", file=sys.stderr)
        sys.exit(1)
        
    pattern = "**/*" if recursive else "*"
    all_files = list(directory.glob(pattern))
    
    images = [f for f in all_files if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS]
    
    if not images:
        print(f"[ERROR] No images (supported: {', '.join(IMAGE_EXTENSIONS)}) found in {directory}.", file=sys.stderr)
        sys.exit(1)
        
    return random.choice(images)

def interactive_choose(directory: Path, recursive: bool = False) -> Path:
    """Interactively lists images in a directory and lets the user choose one."""
    if not directory.exists() or not directory.is_dir():
        print(f"[ERROR] Directory does not exist: {directory}", file=sys.stderr)
        sys.exit(1)
        
    pattern = "**/*" if recursive else "*"
    all_files = list(directory.glob(pattern))
    
    images = [f for f in all_files if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS]
    
    if not images:
        print(f"[ERROR] No images (supported: {', '.join(IMAGE_EXTENSIONS)}) found in {directory}.", file=sys.stderr)
        sys.exit(1)
        
    images = sorted(images)
    print(f"\n[INFO] Found {len(images)} images in {directory}:\n")
    for idx, img in enumerate(images, 1):
        print(f"  [{idx}] {img.name}")
        
    while True:
        try:
            choice = input(f"\nSelect an image number (1-{len(images)}) or 'q' to quit: ").strip()
            if choice.lower() == 'q':
                sys.exit(0)
            
            idx = int(choice)
            if 1 <= idx <= len(images):
                return images[idx - 1]
            else:
                print(f"[WARNING] Please enter a number between 1 and {len(images)}.")
        except ValueError:
            print("[WARNING] Invalid input. Please enter a number.")
        except KeyboardInterrupt:
            print("\n[INFO] Cancelled.")
            sys.exit(0)
        except EOFError:
            print("\n[INFO] Cancelled.")
            sys.exit(0)

def main():
    parser = argparse.ArgumentParser(
        description="kwall - A fast KDE Plasma wallpaper changer utility.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 wallpaper.py set /path/to/image.jpg
  python3 wallpaper.py random /path/to/wallpapers
  python3 wallpaper.py random /path/to/wallpapers -r
  python3 wallpaper.py fetch
  python3 wallpaper.py fetch "cyberpunk, city" --res 2560 1440
"""
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True, help="Commands to execute")
    
    # Set command
    set_parser = subparsers.add_parser("set", help="Set a specific wallpaper image")
    set_parser.add_argument("path", type=str, help="Path to the image file")
    set_parser.add_argument("-f", "--fill-mode", type=str, choices=["stretch", "preserveAspectCrop", "preserveAspectFit", "tile"], help="Specify fill mode")
    
    # Random command
    random_parser = subparsers.add_parser("random", help="Set a random image from a directory")
    random_parser.add_argument("dir", type=str, help="Directory containing wallpaper images")
    random_parser.add_argument("-r", "--recursive", action="store_true", help="Recursively search folders")
    random_parser.add_argument("-f", "--fill-mode", type=str, choices=["stretch", "preserveAspectCrop", "preserveAspectFit", "tile"], help="Specify fill mode")
    
    # Fetch command
    fetch_parser = subparsers.add_parser("fetch", help="Fetch and set a random online image")
    fetch_parser.add_argument("query", type=str, nargs="?", default=None, help="Query search term (e.g. space, nature)")
    fetch_parser.add_argument("--res", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"), default=[1920, 1080], help="Image resolution width and height (default: 1920 1080)")
    fetch_parser.add_argument("-f", "--fill-mode", type=str, choices=["stretch", "preserveAspectCrop", "preserveAspectFit", "tile"], help="Specify fill mode")
    
    # Choose command
    choose_parser = subparsers.add_parser("choose", help="Interactively choose an image from a directory")
    choose_parser.add_argument("dir", type=str, nargs="?", default=".", help="Directory containing wallpaper images (default: current directory)")
    choose_parser.add_argument("-r", "--recursive", action="store_true", help="Recursively search folders")
    choose_parser.add_argument("-f", "--fill-mode", type=str, choices=["stretch", "preserveAspectCrop", "preserveAspectFit", "tile"], help="Specify fill mode")
    
    # URL command
    url_parser = subparsers.add_parser("url", help="Set wallpaper directly from an image URL")
    url_parser.add_argument("url", type=str, help="Direct URL to an image")
    url_parser.add_argument("-f", "--fill-mode", type=str, choices=["stretch", "preserveAspectCrop", "preserveAspectFit", "tile"], help="Specify fill mode")
    
    args = parser.parse_args()
    
    if args.command == "set":
        path = Path(args.path)
        success = set_wallpaper(path, args.fill_mode)
        sys.exit(0 if success else 1)
        
    elif args.command == "random":
        dir_path = Path(args.dir)
        selected_img = get_random_from_dir(dir_path, args.recursive)
        print(f"[INFO] Selected random image: {selected_img.name}")
        success = set_wallpaper(selected_img, args.fill_mode)
        sys.exit(0 if success else 1)
        
    elif args.command == "fetch":
        width, height = args.res
        downloaded_img = fetch_online(args.query, width, height)
        success = set_wallpaper(downloaded_img, args.fill_mode)
        sys.exit(0 if success else 1)
        
    elif args.command == "choose":
        dir_path = Path(args.dir)
        selected_img = interactive_choose(dir_path, args.recursive)
        print(f"[INFO] Selected image: {selected_img.name}")
        success = set_wallpaper(selected_img, args.fill_mode)
        sys.exit(0 if success else 1)
        
    elif args.command == "url":
        downloaded_img = download_direct_url(args.url)
        success = set_wallpaper(downloaded_img, args.fill_mode)
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
