# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python tool for uploading messages and graphics to LED name badges with USB-HID interface (44x11 or 48x12 LED arrays). The badges identify as LSicroelectronics LS32 Custom HID devices.

## Key Commands

### Running the Tool
```bash
# Basic usage - upload text message
python3 ./led-badge-11x44.py "Hello World!"

# For 12x48 display
python3 ./led-badge-12x48.py "Hello World!"

# With multiple messages and modes
python3 ./led-badge-11x44.py -m 6 -s 8 "Hello" "World!"

# Load images
python3 ./led-badge-11x44.py -m 5 :gfx/fablabnbg_logo_44x11.png:

# Run tests
cd tests && python3 run_tests.py
```

### System Dependencies
- **Linux**: `python3-usb python3-pil` (via apt) or `pyhidapi pyusb pillow` (via pip)
- **macOS**: `pyhidapi pillow` (via pip) and `hidapi` (via brew)
- **Windows**: Requires libusb-win32 driver installation

## Architecture

### Core Module Structure
- **lednamebadge.py**: Main module containing all functionality
  - `SimpleTextAndIcons`: Handles text rendering and bitmap generation from text/icons/images
  - `LedNameBadge`: Main class for device communication and message upload
  - `WriteMethod` (abstract): Base class for different USB communication methods
    - `WriteLibUsb`: USB communication via pyusb library
    - `WriteUsbHidApi`: USB communication via pyhidapi
    - `WriteSerial`: Serial communication (for future bluetooth support)

### Entry Points
- **led-badge-11x44.py**: Wrapper for 11x44 LED displays
- **led-badge-12x48.py**: Wrapper for 12x48 LED displays
Both simply import and call `lednamebadge.main()`

### Data Flow
1. Text/images are converted to bitmap data by `SimpleTextAndIcons`
2. Bitmap data is packaged with header containing display modes, speeds, etc.
3. Data is written to device via selected WriteMethod (auto-detects or user-specified)
4. Device shows uploaded messages with configured animations

### Key Features
- Supports up to 8 messages per upload
- Multiple display modes (scroll, drop-down, laser, animation, etc.)
- Builtin icons (heart, bicycle, happy face, etc.)
- Image loading from PNG files
- Animation support (up to 123 frames)
- Brightness control (25%, 50%, 75%, 100%)
- Multi-device support with device selection

## Testing
Tests are in the `tests/` directory and use Python's unittest framework. Run all tests from the tests directory with `python3 run_tests.py`.