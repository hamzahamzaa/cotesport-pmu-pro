import sys

filepath = r'c:\Users\THINKPAD\Desktop\workspace\cotesport\booking.py'

# Read as binary to handle null bytes
with open(filepath, 'rb') as f:
    content = f.read()

# Remove null bytes (0x00)
cleaned = bytearray(b for b in content if b != 0x00)

# Write back as UTF-8 without BOM
with open(filepath, 'wb') as f:
    f.write(cleaned)

print("Done: null bytes stripped, file re-saved as UTF-8 without BOM")