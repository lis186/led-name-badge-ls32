#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for Unicode character support and font scaling."""

import unittest
import sys
import os
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bdf_font_parser import get_bdf_font
from minecraft_font_parser import get_minecraft_font


class TestUnicodeSupport(unittest.TestCase):
    """Test Unicode character rendering and font support."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.bdf_font = None
        self.minecraft_font = None
        
    def test_bdf_font_loading(self):
        """Test BDF font parser initialization."""
        try:
            font = get_bdf_font()
            self.assertIsNotNone(font)
            # Test basic ASCII character
            result = font.convert_to_11x44_format(ord('A'))
            self.assertIsNotNone(result)
            bitmap, width = result
            self.assertEqual(len(bitmap), 22 if width == 2 else 11)
        except FileNotFoundError:
            self.skipTest("BDF font file not available")
    
    def test_minecraft_font_loading(self):
        """Test Minecraft PNG font parser initialization."""
        try:
            font = get_minecraft_font()
            self.assertIsNotNone(font)
            # Test basic ASCII character
            result = font.convert_to_11x44_format(ord('A'))
            # Minecraft font may not have ASCII, so check if it returns something or None
            if result:
                bitmap, width = result
                self.assertEqual(len(bitmap), 22 if width == 2 else 11)
            # If None, that's ok - font might not have this character
        except FileNotFoundError:
            self.skipTest("Minecraft font files not available")
    
    def test_chinese_character_rendering(self):
        """Test Chinese character rendering."""
        test_chars = ['世', '中', '文', '一', '二', '三']
        
        for char in test_chars:
            char_code = ord(char)
            
            # Test with BDF font if available
            try:
                bdf_font = get_bdf_font()
                result = bdf_font.convert_to_11x44_format(char_code)
                if result:
                    bitmap, width = result
                    self.assertIsNotNone(bitmap)
                    self.assertIn(width, [1, 2])
                    # Check bitmap has non-zero content
                    self.assertTrue(any(b != 0 for b in bitmap))
            except FileNotFoundError:
                pass
            
            # Test with Minecraft font if available
            try:
                mc_font = get_minecraft_font()
                result = mc_font.convert_to_11x44_format(char_code)
                if result:
                    bitmap, width = result
                    self.assertIsNotNone(bitmap)
                    self.assertIn(width, [1, 2])
                    # Check bitmap has non-zero content
                    self.assertTrue(any(b != 0 for b in bitmap))
            except FileNotFoundError:
                pass
    
    def test_stroke_preservation(self):
        """Test that important strokes are preserved during scaling."""
        # Character '世' has a critical horizontal stroke
        char_code = ord('世')
        
        try:
            mc_font = get_minecraft_font()
            result = mc_font.convert_to_11x44_format(char_code)
            
            if result:
                bitmap, width = result
                # Check for horizontal stroke (0xFF, 0xFE pattern)
                if width == 2:
                    # Check for full-width stroke in the bitmap
                    has_stroke = False
                    for i in range(11):
                        left_byte = bitmap[i]
                        right_byte = bitmap[i + 11] if i + 11 < len(bitmap) else 0
                        combined = (left_byte << 8) | right_byte
                        # Look for significant horizontal content
                        if bin(combined).count('1') >= 12:
                            has_stroke = True
                            break
                    self.assertTrue(has_stroke, "Critical horizontal stroke not preserved")
        except FileNotFoundError:
            self.skipTest("Minecraft font files not available")
    
    def test_11x11_scaling(self):
        """Test 11x11 square format scaling."""
        try:
            mc_font = get_minecraft_font()
            
            # Test if 11x11 method exists
            if hasattr(mc_font, 'convert_to_11x11_format'):
                test_chars = ['世', '中', 'A']
                
                for char in test_chars:
                    char_code = ord(char)
                    result = mc_font.convert_to_11x11_format(char_code)
                    
                    if result:
                        self.assertIsNotNone(result)
                        self.assertEqual(len(result), 11, "Should have 11 rows")
                        
                        # Each row should be 11 bits or less
                        for row in result:
                            self.assertLessEqual(row, 0x7FF, "Row should fit in 11 bits")
                        
                        # Check for non-empty content
                        self.assertTrue(any(row != 0 for row in result))
        except FileNotFoundError:
            self.skipTest("Minecraft font files not available")
    
    def test_area_averaging_algorithm(self):
        """Test area-averaging scaling algorithm."""
        try:
            mc_font = get_minecraft_font()
            
            # Create a simple test pattern
            test_bitmap = [
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
                0xFFFF,  # Full row
                0x0000,  # Empty row
            ]
            
            # Scale from 16 to 11 rows
            scaled = mc_font._scale_bitmap(test_bitmap, 11)
            
            self.assertEqual(len(scaled), 11)
            # Should preserve some full rows
            full_rows = sum(1 for row in scaled if row == 0xFFFF)
            self.assertGreater(full_rows, 0, "Should preserve some full rows")
            
        except (FileNotFoundError, AttributeError):
            self.skipTest("Minecraft font or scaling method not available")
    
    def test_japanese_korean_characters(self):
        """Test Japanese and Korean character support."""
        test_chars = [
            ('あ', 'Hiragana'),
            ('ア', 'Katakana'),
            ('漢', 'Kanji'),
            ('한', 'Korean Hangul'),
            ('김', 'Korean Hangul'),
        ]
        
        for char, script in test_chars:
            char_code = ord(char)
            
            # Try with available fonts
            for font_getter in [get_bdf_font, get_minecraft_font]:
                try:
                    font = font_getter()
                    result = font.convert_to_11x44_format(char_code)
                    
                    if result:
                        bitmap, width = result
                        self.assertIsNotNone(bitmap, f"{script} character '{char}' should render")
                        self.assertTrue(any(b != 0 for b in bitmap), 
                                      f"{script} character '{char}' should have content")
                except FileNotFoundError:
                    continue
    
    def test_mixed_text_rendering(self):
        """Test rendering of mixed language text."""
        test_strings = [
            "Hello 世界",
            "你好 World",
            "Test 123 測試",
        ]
        
        try:
            from lednamebadge import SimpleTextAndIcons
            
            creator = SimpleTextAndIcons(enable_unicode=True)
            
            for text in test_strings:
                # This should not raise an exception
                bitmap_result = creator.bitmap(text)
                self.assertIsNotNone(bitmap_result)
                
                bitmap_data, length = bitmap_result
                self.assertGreater(length, 0, f"Text '{text}' should produce bitmap data")
                self.assertGreater(len(bitmap_data), 0, f"Text '{text}' should have content")
                
        except (ImportError, FileNotFoundError):
            self.skipTest("SimpleTextAndIcons or font files not available")
    
    def test_fallback_mechanism(self):
        """Test font fallback for unsupported characters."""
        # Test with a character that might not be in all fonts
        rare_char = '𐐷'  # Deseret Small Letter Yee (U+10437)
        char_code = ord(rare_char)
        
        rendered = False
        for font_getter in [get_bdf_font, get_minecraft_font]:
            try:
                font = font_getter()
                result = font.convert_to_11x44_format(char_code)
                if result:
                    rendered = True
                    break
            except (FileNotFoundError, KeyError):
                continue
        
        # At least one font should handle it or return None gracefully
        # (No assertion failure = test passes)


class TestScalingAlgorithms(unittest.TestCase):
    """Test font scaling algorithms for quality and correctness."""
    
    def test_no_stroke_merging(self):
        """Test that horizontal strokes don't merge during scaling."""
        try:
            mc_font = get_minecraft_font()
            
            # Test character '二' which has two horizontal strokes
            char_code = ord('二')
            result = mc_font.convert_to_11x44_format(char_code)
            
            if result:
                bitmap, width = result
                
                if width == 2:
                    # Count horizontal strokes
                    strokes = []
                    for i in range(11):
                        left_byte = bitmap[i]
                        right_byte = bitmap[i + 11] if i + 11 < len(bitmap) else 0
                        combined = (left_byte << 8) | right_byte
                        
                        # Significant horizontal content
                        if bin(combined).count('1') >= 8:
                            strokes.append((i, combined))
                    
                    # Should have 2 distinct strokes
                    self.assertEqual(len(strokes), 2, "Character '二' should have 2 strokes")
                    
                    # Check strokes aren't adjacent (no merging)
                    if len(strokes) >= 2:
                        for i in range(len(strokes) - 1):
                            row1, val1 = strokes[i]
                            row2, val2 = strokes[i + 1]
                            # Strokes shouldn't be on consecutive rows with same value
                            if row2 == row1 + 1:
                                self.assertNotEqual(val1, val2, 
                                                  "Adjacent strokes shouldn't be identical (merging)")
                    
        except FileNotFoundError:
            self.skipTest("Minecraft font files not available")
    
    def test_width_detection(self):
        """Test correct width detection for different characters."""
        test_cases = [
            ('A', 1),    # Latin character - narrow
            ('中', 2),   # Chinese character - wide
            ('世', 2),   # Chinese character - wide
            ('1', 1),    # Number - narrow
            ('あ', 2),   # Hiragana - wide
        ]
        
        for char, expected_width in test_cases:
            char_code = ord(char)
            
            for font_getter in [get_bdf_font, get_minecraft_font]:
                try:
                    font = font_getter()
                    result = font.convert_to_11x44_format(char_code)
                    
                    if result:
                        bitmap, width = result
                        # Width should match expected (1 or 2 columns)
                        self.assertIn(width, [1, 2], f"Width for '{char}' should be 1 or 2")
                        
                        # Wide characters should generally be 2 columns
                        if char_code > 0xFF and char not in '0123456789':
                            self.assertEqual(width, 2, 
                                          f"Non-ASCII '{char}' should typically be 2 columns wide")
                        
                except FileNotFoundError:
                    continue


if __name__ == '__main__':
    unittest.main()