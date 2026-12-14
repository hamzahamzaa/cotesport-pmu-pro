p = r'booking.py'
with open(p, encoding='utf-8') as f:
    lines = f.readlines()
lines[190] = '            print(f"3. Traitement de {len(picks)} matchs...")\n'
with open(p, 'w', encoding='utf-8') as f:
    f.writelines(lines)
print("Fixed line 191")