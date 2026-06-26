# kwall - KDE Plasma Wallpaper Changer

A lightweight, fast Python command-line utility to programmatically change wallpapers on the KDE Plasma desktop environment. It operates with zero external Python library dependencies, using native KDE Plasma tools (`plasma-apply-wallpaperimage`) and falling back to D-Bus command injection if necessary.

## Features

- **Set Specific Image**: Immediately set a local image file as your wallpaper.
- **Set Direct URL**: Provide a direct link to an image on the web and instantly apply it.
- **Choose Image**: Interactively select an image from a local folder using a numbered list.
- **Set Random Image**: Select and set a random image from a local folder (optionally scanning subdirectories recursively).
- **Fetch Random Wallpaper**: Fetch a high-resolution, desktop-oriented random image from the Wallhaven API and apply it.
- **Auto-Fit Engine**: Intelligently upscales and automatically fits images to your screen resolution using a smart blurred background canvas. No more black bars or badly cropped photos!
- **Auto-caching**: Keeps a localized cache of downloaded online wallpapers under `~/.cache/cachy-wall/` and automatically purges old cache files to limit disk footprint (retains up to 10 latest files).

## Prerequisites

- Operating System: Linux
- Desktop Environment: KDE Plasma (uses `plasma-apply-wallpaperimage`, `qdbus`, or `dbus-send`)
- Python 3.x
- `Pillow` (for the Auto-Fit Image Engine)

## Installation & Setup

1. Clone or download this repository to your system:
   ```bash
   git clone https://github.com/yourusername/cachy_scripts.git
   cd cachy_scripts
   ```

2. (Optional but recommended) Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv venv
   ./venv/bin/pip install -r requirements.txt
   ```
   *(Note: If you skip this, the script will still work, but the Auto-Fit quality engine will be disabled).*

3. Run the script using the virtual environment:
   ```bash
   ./venv/bin/python wallpaper.py --help
   ```

4. (Optional but highly recommended) Create an alias to run it from anywhere. Open your shell configuration (e.g., `~/.bashrc`, `~/.zshrc`, or `~/.bash_aliases`) and add:
   ```bash
   alias kwall="/absolute/path/to/cachy_scripts/wallpaper.py"
   ```
   *Replace `/absolute/path/to/` with the actual path to the directory containing the script.*

3. Reload your shell configuration:
   ```bash
   source ~/.bashrc
   ```

## Usage

### 1. Set a Specific Wallpaper
Set a specific local image file as the background:
```bash
./wallpaper.py set /path/to/image.jpg
```
You can also specify a fill mode (choices: `stretch`, `preserveAspectCrop`, `preserveAspectFit`, `tile`):
```bash
./wallpaper.py set /path/to/image.jpg --fill-mode preserveAspectCrop
```

### 2. Choose an Image Interactively
List all images in a directory and choose one by typing its number:
```bash
./wallpaper.py choose /path/to/images/directory
```
If you don't provide a path, it defaults to the current directory:
```bash
./wallpaper.py choose
```

### 3. Set a Random Wallpaper from a Local Folder
Pick a random image from a directory:
```bash
./wallpaper.py random /path/to/images/directory
```
To scan subfolders recursively, add the `-r` or `--recursive` flag:
```bash
./wallpaper.py random /path/to/images/directory --recursive
```

### 4. Set a Wallpaper from a Direct URL
If you have a link to a specific image, you can download and set it instantly:
```bash
./wallpaper.py url https://example.com/path/to/image.jpg
```

### 5. Fetch and Set a Random Online Wallpaper
Download a random 1920x1080 image and set it immediately:
```bash
./wallpaper.py fetch
```
Fetch a random image matching a keyword or category (e.g. "nature", "space", "minimal"):
```bash
./wallpaper.py fetch "space"
```
Specify a custom resolution (e.g., for a 1440p monitor):
```bash
./wallpaper.py fetch --res 2560 1440
```

## Pushing to GitHub

To store this utility on your GitHub profile:

1. Initialize Git in the project directory:
   ```bash
   git init
   ```
2. Add the files to your staging area:
   ```bash
   git add .
   ```
3. Commit the changes:
   ```bash
   git commit -m "Initial commit: KDE Plasma wallpaper changer script"
   ```
4. Create a new repository on GitHub.
5. Link your local repository to GitHub and push:
   ```bash
   git branch -M main
   git remote add origin https://github.com/your-username/your-repository-name.git
   git push -u origin main
   ```

## License

This project is licensed under the MIT License.
