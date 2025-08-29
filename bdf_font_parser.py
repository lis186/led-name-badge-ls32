#!/usr/bin/env python3
# -*- encoding: utf-8 -*-
#
# BDF Font Parser for LED Badge
# Parses BDF font files to extract character bitmaps for Unicode support
#

import os
import re
from array import array


class BDFFont:
    """Parser for BDF (Bitmap Distribution Format) font files."""
    
    def __init__(self, bdf_file_path=None):
        """Initialize BDF font parser.
        
        Args:
            bdf_file_path: Path to BDF font file. If None, uses UnifontEX if available.
        """
        self.characters = {}
        self.font_height = 16
        self.font_width = 16
        
        if bdf_file_path is None:
            # Try to use UnifontEX from reference directory
            script_dir = os.path.dirname(os.path.abspath(__file__))
            default_bdf = os.path.join(script_dir, 'reference', 'UnifontEX', 'UnifontExMono-16.bdf')
            if os.path.exists(default_bdf):
                bdf_file_path = default_bdf
        
        if bdf_file_path and os.path.exists(bdf_file_path):
            self.load_bdf(bdf_file_path)
    
    def load_bdf(self, filepath):
        """Load and parse a BDF font file.
        
        Args:
            filepath: Path to the BDF file
        """
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                self._parse_bdf(f)
        except Exception as e:
            print(f"Error loading BDF font: {e}")
    
    def _parse_bdf(self, file):
        """Parse BDF file content.
        
        Args:
            file: File object to read from
        """
        current_char = None
        current_encoding = None
        current_bitmap = []
        in_bitmap = False
        
        for line in file:
            line = line.strip()
            
            if line.startswith('FONTBOUNDINGBOX'):
                parts = line.split()
                if len(parts) >= 3:
                    self.font_width = int(parts[1])
                    self.font_height = int(parts[2])
            
            elif line.startswith('STARTCHAR'):
                current_char = line[10:].strip()
                current_bitmap = []
            
            elif line.startswith('ENCODING'):
                current_encoding = int(line.split()[1])
            
            elif line == 'BITMAP':
                in_bitmap = True
            
            elif line == 'ENDCHAR':
                if current_encoding is not None and current_bitmap:
                    self.characters[current_encoding] = current_bitmap
                current_char = None
                current_encoding = None
                current_bitmap = []
                in_bitmap = False
            
            elif in_bitmap and line:
                # Parse hex bitmap data
                try:
                    current_bitmap.append(line)
                except:
                    pass
    
    def get_character(self, char_code):
        """Get bitmap for a character.
        
        Args:
            char_code: Unicode code point of the character
            
        Returns:
            List of hex strings representing the bitmap, or None if not found
        """
        return self.characters.get(char_code)
    
    def convert_to_11x44_format(self, char_code, target_height=11):
        """Convert character bitmap to 11-pixel height format for LED badge.
        
        Args:
            char_code: Unicode code point of the character
            target_height: Target height in pixels (default 11 for LED badge)
            
        Returns:
            Tuple of (bitmap_array, width_in_columns) or None if character not found
        """
        hex_lines = self.get_character(char_code)
        if not hex_lines:
            return None
        
        # Convert hex strings to binary arrays
        binary_rows = []
        for hex_line in hex_lines:
            # Convert hex to integer then to binary
            try:
                value = int(hex_line, 16)
                # For 16-bit wide characters, we need 2 bytes per row
                if self.font_width <= 8:
                    binary_rows.append(value & 0xFF)
                else:
                    # For wider characters, store as 16-bit value
                    binary_rows.append(value)
            except:
                binary_rows.append(0)
        
        # Scale to target height using intelligent scaling
        if len(binary_rows) > target_height:
            binary_rows = self._scale_bitmap_intelligent(binary_rows, target_height)
        elif len(binary_rows) < target_height:
            # Pad with empty rows at bottom
            while len(binary_rows) < target_height:
                binary_rows.append(0)
        
        # Convert to LED badge format (11 bytes for 11x8 character)
        result = array('B')
        
        # For CJK characters (full-width), we need to handle 16-pixel width
        if self.font_width > 8 and any(row > 0xFF for row in binary_rows):
            # Full-width character - split into two columns
            left_column = array('B')
            right_column = array('B')
            
            for row in binary_rows:
                if isinstance(row, int):
                    left_column.append((row >> 8) & 0xFF)
                    right_column.append(row & 0xFF)
                else:
                    left_column.append(0)
                    right_column.append(0)
            
            result.extend(left_column)
            result.extend(right_column)
            return result, 2  # 2 columns wide
        else:
            # Single-width character
            for row in binary_rows:
                result.append(row & 0xFF)
            return result, 1  # 1 column wide
    
    def _scale_bitmap_intelligent(self, binary_rows, target_height):
        """Intelligently scale bitmap from source height to target height.
        
        Uses proportional sampling to preserve character structure without cropping.
        
        Args:
            binary_rows: List of integers representing bitmap rows
            target_height: Target height in pixels
            
        Returns:
            List of scaled bitmap rows
        """
        source_height = len(binary_rows)
        if source_height == target_height:
            return binary_rows
        
        scaled_rows = []
        scale_factor = source_height / target_height
        
        for target_row in range(target_height):
            # Map target row to source position
            source_pos = (target_row + 0.5) * scale_factor - 0.5
            
            # Get the two nearest source rows
            source_row_low = int(source_pos)
            source_row_high = source_row_low + 1
            
            # Handle boundary conditions
            if source_row_low < 0:
                source_row_low = 0
            if source_row_high >= source_height:
                source_row_high = source_height - 1
                
            # Calculate interpolation weight
            weight = source_pos - source_row_low
            
            # Get pixel values from both rows
            low_pixels = binary_rows[source_row_low] if source_row_low < source_height else 0
            high_pixels = binary_rows[source_row_high] if source_row_high < source_height else 0
            
            # Interpolate each bit independently
            result_pixels = 0
            max_bits = 16 if max(low_pixels, high_pixels) > 0xFF else 8
            
            for bit in range(max_bits):
                bit_mask = 1 << bit
                
                # Check if bit is set in source rows
                low_bit = 1 if (low_pixels & bit_mask) else 0
                high_bit = 1 if (high_pixels & bit_mask) else 0
                
                # Interpolate between the two bits
                interpolated = low_bit * (1 - weight) + high_bit * weight
                
                # Use threshold of 0.5 to determine final bit value
                if interpolated >= 0.5:
                    result_pixels |= bit_mask
            
            scaled_rows.append(result_pixels)
        
        return scaled_rows

    def has_character(self, char):
        """Check if a character is available in the font.
        
        Args:
            char: Character or its Unicode code point
            
        Returns:
            Boolean indicating if character is available
        """
        if isinstance(char, str):
            char_code = ord(char)
        else:
            char_code = char
        return char_code in self.characters


# Singleton instance for global use
_bdf_font_instance = None


def get_bdf_font():
    """Get or create the global BDF font instance.
    
    Returns:
        BDFFont instance
    """
    global _bdf_font_instance
    if _bdf_font_instance is None:
        _bdf_font_instance = BDFFont()
    return _bdf_font_instance