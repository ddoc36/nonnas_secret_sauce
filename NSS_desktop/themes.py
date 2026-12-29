"""The color themes of NSS: the same eleven in the desktop app, in the phone app (docs/style.css) and in the browser extension.

bg page, card raised surface, text / text2, line borders, primary filled buttons with "on" as their text, primary_text the same
color as text, shelf the shelf under the jars, lid / lid2 / paper / ink the jar's lid and label, ok success."""
DEFAULT = "nero"
THEMES = {
    "nero": dict(bg="#000000", card="#141414", text="#F4F4F2", text2="#A6A6A6", line="#2E2E2E", primary="#C83722", on="#FFFFFF", primary_text="#FF8D78", shelf="#4D4D4D", edge="#262626", lid="#C5331F", lid2="#A82816", paper="#FBF6E9", ink="#8E2213", ok="#2F7A38", sidebar="#0C0C0C", danger="#FF9A8A", basil="#8FCF5F", hover="#AC2F1D", soft="#2A2A2A", glass="#666666", dark=True),
    "persiane": dict(bg="#15251E", card="#1F352B", text="#F1F5EE", text2="#A7BBAF", line="#33503F", primary="#C83722", on="#FFFFFF", primary_text="#FF8D78", shelf="#4B7560", edge="#2C4A3B", lid="#C5331F", lid2="#A82816", paper="#FBF6E9", ink="#8E2213", ok="#2F7A38", sidebar="#1B2F26", danger="#FF9A8A", basil="#8FCF5F", hover="#AC2F1D", soft="#34483E", glass="#717C75", dark=True),
    "pomodoro": dict(bg="#FBF3E7", card="#FFFFFF", text="#2E1710", text2="#70524A", line="#E6D3BF", primary="#B52D1B", on="#FFFFFF", primary_text="#A52817", shelf="#A9673F", edge="#7A4628", lid="#B52D1B", lid2="#931F10", paper="#FFF9EE", ink="#8E2213", ok="#2F7A38", sidebar="#FDFAF5", danger="#A11D12", basil="#2F6B27", hover="#9C2717", soft="#EAE8E7", glass="#A5978D", dark=False),
    "basilico": dict(bg="#EDF4E4", card="#FFFFFF", text="#17280F", text2="#4B5E40", line="#CFDDC0", primary="#2F6B27", on="#FFFFFF", primary_text="#2A6023", shelf="#8AA466", edge="#5F7842", lid="#3E7D32", lid2="#2E6125", paper="#FCFBF0", ink="#245A1D", ok="#2F6B27", sidebar="#F8FBF4", danger="#A11D12", basil="#2F6B27", hover="#285C22", soft="#E8EAE7", glass="#939E8B", dark=False),
    "limone": dict(bg="#FFF3BF", card="#FFFDF2", text="#262105", text2="#5F5516", line="#E8D77F", primary="#1C4C8A", on="#FFFFFF", primary_text="#1C4C8A", shelf="#C49B1F", edge="#8F7012", lid="#1C4C8A", lid2="#143A6B", paper="#FFFDF2", ink="#1C4C8A", ok="#2F6E36", sidebar="#FFF9DE", danger="#A11D12", basil="#2F6B27", hover="#184177", soft="#E9E7DA", glass="#A49B71", dark=False),
    "amalfi": dict(bg="#0E1D33", card="#192D49", text="#EEF4FB", text2="#A8BDD8", line="#2E4A70", primary="#F2B83A", on="#1D1605", primary_text="#FFC95C", shelf="#3E6795", edge="#27456A", lid="#EBAA22", lid2="#C88B0E", paper="#F6F9FD", ink="#153B66", ok="#2F7D5A", sidebar="#152740", danger="#FF9A8A", basil="#8FCF5F", hover="#F4C256", soft="#2E415B", glass="#6C7787", dark=True),
    "melanzana": dict(bg="#22142A", card="#33203D", text="#F7EFF9", text2="#C5AECD", line="#503661", primary="#F08A72", on="#2A0F0A", primary_text="#FFA28D", shelf="#74507F", edge="#4E3359", lid="#8E4A9E", lid2="#723A80", paper="#FBF3F8", ink="#5A2367", ok="#3C7A4C", sidebar="#2C1B35", danger="#FF9A8A", basil="#8FCF5F", hover="#F29A86", soft="#473550", glass="#7B7081", dark=True),
    "tiramisu": dict(bg="#241812", card="#37261C", text="#F8F0E6", text2="#CBB4A1", line="#56392A", primary="#E3A85C", on="#24150A", primary_text="#F0BC76", shelf="#80573B", edge="#573825", lid="#A75A2C", lid2="#8A451F", paper="#FBF1E0", ink="#5C2F14", ok="#4E7A35", sidebar="#2F2018", danger="#FF9A8A", basil="#8FCF5F", hover="#E7B473", soft="#4A3A30", glass="#7D736B", dark=True),
    "lavagna": dict(bg="#131415", card="#202224", text="#F3F3F1", text2="#ADAFB1", line="#393C3F", primary="#F0F0EC", on="#161718", primary_text="#FFFFFF", shelf="#565A5E", edge="#34373A", lid="#D9D9D4", lid2="#B6B7B2", paper="#FFFFFF", ink="#1B1C1D", ok="#3C7A4C", sidebar="#1B1C1E", danger="#FF9A8A", basil="#8FCF5F", hover="#F2F2EF", soft="#353738", glass="#717271", dark=True),
    "terracotta": dict(bg="#F2DECF", card="#FFF8F2", text="#34190D", text2="#6B4132", line="#DFC0AB", primary="#1F5F5A", on="#FFFFFF", primary_text="#1C5753", shelf="#BE6C45", edge="#8C4A2D", lid="#A8441F", lid2="#8A3414", paper="#FFF8F2", ink="#8A3414", ok="#1F5F5A", sidebar="#FAEEE4", danger="#A11D12", basil="#2F6B27", hover="#1B524D", soft="#EBE2DB", glass="#A28B7E", dark=False),
    "fragola": dict(bg="#FDE9ED", card="#FFFFFF", text="#3B1020", text2="#7A4254", line="#F3C6D1", primary="#B01E55", on="#FFFFFF", primary_text="#A31A4E", shelf="#D7869C", edge="#A95A70", lid="#B01E55", lid2="#8C1542", paper="#FFF8F9", ink="#8C1542", ok="#2F7A45", sidebar="#FEF6F8", danger="#A11D12", basil="#2F6B27", hover="#971A49", soft="#EBE7E9", glass="#AC8E97", dark=False),
}


def normalize(name):
    """A theme that exists. NSS 2.0 had "system", "light" and "dark": light becomes the closest light theme, the others black."""
    return name if isinstance(name, str) and name in THEMES else "pomodoro" if name == "light" else DEFAULT


def mix(a, b, k):
    """The color k (0..1) of the way from a to b."""
    pair = [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * k) for x, y in zip(*pair))
