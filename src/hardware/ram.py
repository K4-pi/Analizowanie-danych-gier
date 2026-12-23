import re

UNIT_SCORES = {"KB": 1 / 1024, "MB": 1, "GB": 1024, "TB": 1024 * 1024}

MAX_SCORE = 128 * 1024


def ram_score(value, sufix):
    if sufix not in UNIT_SCORES:
        return None
    score = round(int(value) * UNIT_SCORES[sufix])
    return score if score <= MAX_SCORE else None


def parse_ram(arg):
    if arg is None:
        return

    tokens = re.sub(r"(\d+(?:\.\d+)?)\s*(GB|MB|TB|KB)", 
            r"\1 \2", arg, 
            flags=re.IGNORECASE).split()
    
    if len(tokens) < 2: return
    
    value, sufix = tokens[0], tokens[1].upper()

    if not value.isdigit() or len(sufix) != 2: return
    
    return value, sufix


def get_ram(arg):
    parsed = parse_ram(arg)
    if parsed is None:
        return

    value, sufix = parsed
    print(f"memory: {value} {sufix}")
    print(f"Score = {ram_score(value, sufix)}")
