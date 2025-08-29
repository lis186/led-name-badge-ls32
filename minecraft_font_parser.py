#!/usr/bin/env python3
# -*- encoding: utf-8 -*-
#
# Minecraft PNG Font Parser for LED Badge
# Extracts character bitmaps from Minecraft font PNG sheets
#

import os
from array import array
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class MinecraftFont:
    """Parser for Minecraft PNG font sheets."""
    
    def __init__(self, font_directory=None):
        """Initialize Minecraft font parser.
        
        Args:
            font_directory: Path to directory containing unicode_page_XX.png files
        """
        self.font_directory = font_directory
        self.loaded_pages = {}
        
        if font_directory is None:
            # Try to use extracted Minecraft fonts from reference directory
            script_dir = os.path.dirname(os.path.abspath(__file__))
            default_font_dir = os.path.join(script_dir, 'extracted', 'assets', 'minecraft', 'textures', 'font')
            if os.path.exists(default_font_dir):
                self.font_directory = default_font_dir
    
    def _load_page(self, page_num):
        """Load a Unicode page PNG file.
        
        Args:
            page_num: Page number (0x00 to 0xFF)
            
        Returns:
            PIL Image object or None if not found
        """
        if not PIL_AVAILABLE:
            print("Warning: PIL not available, cannot load Minecraft fonts")
            return None
            
        if not self.font_directory:
            return None
            
        page_key = f"{page_num:02x}"
        if page_key in self.loaded_pages:
            return self.loaded_pages[page_key]
        
        page_file = os.path.join(self.font_directory, f"unicode_page_{page_key}.png")
        if os.path.exists(page_file):
            try:
                img = Image.open(page_file)
                # Keep original format for palette-based images
                self.loaded_pages[page_key] = img
                return img
            except Exception as e:
                print(f"Error loading page {page_key}: {e}")
                return None
        
        return None
    
    def get_character_bitmap(self, char_code):
        """Extract character bitmap from PNG font sheet.
        
        Args:
            char_code: Unicode code point
            
        Returns:
            List of integers representing bitmap rows, or None if not found
        """
        # Calculate which page and position
        page_num = char_code >> 8  # High byte
        char_pos = char_code & 0xFF  # Low byte
        
        # Load the page
        page_img = self._load_page(page_num)
        if not page_img:
            return None
        
        # Calculate character position in 16x16 grid
        char_x = (char_pos & 0x0F) * 16  # Column (0-15) * 16
        char_y = (char_pos >> 4) * 16    # Row (0-15) * 16
        
        # Extract 16x16 character region
        char_region = page_img.crop((char_x, char_y, char_x + 16, char_y + 16))
        
        # Convert to bitmap data
        bitmap_rows = []
        for y in range(16):
            row_value = 0
            for x in range(16):
                pixel = char_region.getpixel((x, y))
                # For palette images: usually 1 = black (character), 0 = white (background)
                if pixel == 1:  # Character pixel
                    row_value |= (1 << (15 - x))  # MSB first
            bitmap_rows.append(row_value)
        
        return bitmap_rows
    
    def convert_to_11x44_format(self, char_code, target_height=11):
        """Convert character bitmap to LED badge format.
        
        Args:
            char_code: Unicode code point
            target_height: Target height in pixels (default 11)
            
        Returns:
            Tuple of (bitmap_array, width_in_columns) or None
        """
        bitmap_rows = self.get_character_bitmap(char_code)
        if not bitmap_rows:
            return None
        
        # Scale from 16 rows to target_height rows using intelligent sampling
        if len(bitmap_rows) != target_height:
            bitmap_rows = self._scale_bitmap(bitmap_rows, target_height)
        
        # Convert to LED badge format
        result = array('B')
        
        # Check if this is a full-width character (has pixels in right half)
        is_full_width = any(row & 0x00FF for row in bitmap_rows)
        
        if is_full_width:
            # Full-width character - split into two 8-bit columns
            for row in bitmap_rows:
                result.append((row >> 8) & 0xFF)  # Left byte
            for row in bitmap_rows:
                result.append(row & 0xFF)         # Right byte
            return result, 2
        else:
            # Half-width character - single 8-bit column
            for row in bitmap_rows:
                result.append((row >> 8) & 0xFF)  # Use left byte only
            return result, 1
    
    def _scale_bitmap(self, bitmap_rows, target_height):
        """Scale bitmap vertically using improved area-averaging to avoid stroke merging.
        
        Args:
            bitmap_rows: List of row values
            target_height: Target number of rows
            
        Returns:
            List of scaled row values
        """
        source_height = len(bitmap_rows)
        if source_height == target_height:
            return bitmap_rows
        
        scaled_rows = []
        scale_factor = source_height / target_height
        
        # Step 1: Calculate contributions for all target rows
        target_contributions = []
        for target_row in range(target_height):
            target_start = target_row * scale_factor
            target_end = (target_row + 1) * scale_factor
            
            bit_accumulators = [0.0] * 16
            source_weights = {}  # Track weight per source row
            
            first_source = int(target_start)
            last_source = min(source_height - 1, int(target_end))
            
            for source_row in range(first_source, last_source + 1):
                source_start = float(source_row)
                source_end = float(source_row + 1)
                
                overlap_start = max(target_start, source_start)
                overlap_end = min(target_end, source_end)
                overlap = max(0, overlap_end - overlap_start)
                
                if overlap > 0:
                    weight = overlap / (target_end - target_start)
                    source_weights[source_row] = weight
                    source_value = bitmap_rows[source_row]
                    
                    for bit_pos in range(16):
                        if source_value & (1 << (15 - bit_pos)):
                            bit_accumulators[bit_pos] += weight
            
            target_contributions.append((bit_accumulators, source_weights))
        
        # Step 2: Resolve stroke conflicts using winner-takes-all for important strokes
        stroke_assignments = {}  # source_row -> target_row mapping for strokes
        
        for source_row in range(source_height):
            if self._is_stroke_row(bitmap_rows[source_row]):
                # Find target row with highest weight for this stroke
                best_target = -1
                best_weight = 0
                
                for target_row in range(target_height):
                    _, source_weights = target_contributions[target_row]
                    if source_row in source_weights and source_weights[source_row] > best_weight:
                        best_weight = source_weights[source_row]
                        best_target = target_row
                
                if best_target >= 0:
                    stroke_assignments[source_row] = best_target
        
        # Step 3: Generate final bitmap with stroke conflict resolution
        for target_row in range(target_height):
            bit_accumulators, source_weights = target_contributions[target_row]
            target_value = 0
            
            # Process each bit position
            for bit_pos in range(16):
                accumulated_weight = 0
                
                for source_row, weight in source_weights.items():
                    source_value = bitmap_rows[source_row]
                    bit_set = bool(source_value & (1 << (15 - bit_pos)))
                    
                    if bit_set:
                        # For stroke rows, only count if assigned to this target
                        if self._is_stroke_row(source_value):
                            if stroke_assignments.get(source_row) == target_row:
                                accumulated_weight += weight
                        else:
                            # Non-stroke rows use normal area averaging
                            accumulated_weight += weight
                
                if accumulated_weight >= 0.25:
                    target_value |= (1 << (15 - bit_pos))
            
            scaled_rows.append(target_value)
        
        return scaled_rows
    
    def _scale_bitmap_horizontal(self, bitmap_rows, target_width):
        """Scale bitmap horizontally using area-averaging to avoid stroke merging.
        
        Args:
            bitmap_rows: List of row values (16-bit integers)
            target_width: Target width in pixels
            
        Returns:
            List of scaled row values
        """
        if target_width == 16:
            return bitmap_rows
        
        scaled_rows = []
        scale_factor = 16 / target_width
        
        for row_value in bitmap_rows:
            # Convert row to bit array for processing
            source_bits = [(row_value >> (15 - i)) & 1 for i in range(16)]
            
            # Calculate contributions for each target bit
            target_bits = []
            for target_bit in range(target_width):
                target_start = target_bit * scale_factor
                target_end = (target_bit + 1) * scale_factor
                
                bit_accumulator = 0.0
                first_source = int(target_start)
                last_source = min(15, int(target_end))
                
                for source_bit in range(first_source, last_source + 1):
                    source_start = float(source_bit)
                    source_end = float(source_bit + 1)
                    
                    overlap_start = max(target_start, source_start)
                    overlap_end = min(target_end, source_end)
                    overlap = max(0, overlap_end - overlap_start)
                    
                    if overlap > 0:
                        weight = overlap / (target_end - target_start)
                        if source_bits[source_bit]:
                            bit_accumulator += weight
                
                # Convert to binary with threshold
                target_bits.append(1 if bit_accumulator >= 0.5 else 0)
            
            # Convert target bits back to integer
            target_value = 0
            for i, bit in enumerate(target_bits):
                if bit:
                    target_value |= (1 << (target_width - 1 - i))
            
            scaled_rows.append(target_value)
        
        return scaled_rows
    
    def convert_to_11x11_format(self, char_code):
        """Convert character bitmap to 11x11 square format.
        
        Args:
            char_code: Unicode code point
            
        Returns:
            List of 11 integers representing 11-bit rows, or None
        """
        bitmap_rows = self.get_character_bitmap(char_code)
        if not bitmap_rows:
            return None
        
        # Scale vertically from 16 to 11 rows
        vertical_scaled = self._scale_bitmap(bitmap_rows, 11)
        
        # Scale horizontally from 16 to 11 bits
        horizontal_scaled = self._scale_bitmap_horizontal(vertical_scaled, 11)
        
        return horizontal_scaled
    
    def _is_stroke_row(self, row_value):
        """Check if a row represents a significant horizontal stroke.
        
        Args:
            row_value: Integer representing bitmap row
            
        Returns:
            Boolean indicating if this is a stroke row
        """
        if row_value == 0:
            return False
        
        bit_count = bin(row_value).count('1')
        return bit_count >= 8  # Substantial horizontal content
    
    def has_character(self, char):
        """Check if character is available.
        
        Args:
            char: Character or Unicode code point
            
        Returns:
            Boolean
        """
        if isinstance(char, str):
            char_code = ord(char)
        else:
            char_code = char
        
        # Check if the page exists
        page_num = char_code >> 8
        page_file = os.path.join(self.font_directory, f"unicode_page_{page_num:02x}.png")
        return os.path.exists(page_file)


# Singleton instance for global use
_minecraft_font_instance = None


def get_minecraft_font():
    """Get or create the global Minecraft font instance.
    
    Returns:
        MinecraftFont instance
    """
    global _minecraft_font_instance
    if _minecraft_font_instance is None:
        _minecraft_font_instance = MinecraftFont()
    return _minecraft_font_instance