import re

# (pattern, approximate score)
CPU_SCORES = [
    (r"80386", 2),
    (r"pentium(?! ?(4|iv\b|iii\b|ii\b|d\b|dual))", 30),
    (r"pentium ii\b", 80),
    (r"pentium iii\b", 150),
    (r"pentium ?(4|iv\b)", 300),
    (r"athlon(?!.{0,8}x2)", 350),
    (r"pentium d\b", 600),
    (r"dual[- ]?core", 900),
    (r"athlon.{0,8}x2", 1000),
    (r"core ?2 ?duo", 1100),
    (r"a8-7600", 3000),
    (r"\bi3\b", 3600),
    (r"\bi5\b", 5000),
    (r"\bi7\b", 8000),
]

INTEL = {
    "3": {1: 2000, 2: 2200, 4: 3500, 6: 4100, 8: 6100, 10: 8600, 12: 13500, 14: 15000},
    "5": {1: 2500, 2: 4100, 4: 4800, 6: 6100, 8: 9200, 10: 12000, 12: 19000, 14: 25000},
    "7": {1: 2800, 2: 5300, 4: 7000, 6: 8000, 8: 13000, 10: 16500, 12: 31000, 14: 50000},
    "9": {9: 18000, 10: 20000, 12: 40000, 14: 58000},
}
RYZEN = {
    "3": {1: 6300, 3: 11500},
    "5": {1: 12000, 3: 17500, 5: 21500, 7: 27000, 9: 30000},
    "7": {1: 14500, 3: 22500, 5: 27500, 7: 35000, 9: 37000},
    "9": {3: 31000, 5: 38000, 7: 52000, 9: 55000},
}
OTHER = [(r"ultra 5", 30000), (r"ultra 7", 45000), (r"ultra 9", 60000),
         (r"fx[- ]?4\d{3}", 3000), (r"fx[- ]?6\d{3}", 4200), (r"fx[- ]?8\d{3}", 6000),
         (r"core ?2 ?quad", 2000), (r"phenom", 2000)]


def by_gen(table, gen):
    older = [g for g in table if g <= gen]
    return table[max(older, default=min(table))]


def cpu_score(arg):
    if not arg:
        return None
    s = re.sub(r"®|™|\((?:R|TM)\)", "", arg, flags=re.I)
    found = [v for pat, v in CPU_SCORES + OTHER
             if not pat.startswith(r"\bi") and re.search(pat, s, re.I)]

    for tier, model in re.findall(r"\bi([3579])\b(?:[- ]+(\d{3,5}))?", s, re.I):
        if len(model) == 5 or model[:2] in ("10", "11"):
            gen = int(model[:2])
        elif len(model) == 4:
            gen = int(model[0])
        else:
            gen = 1
        found.append(by_gen(INTEL[tier], gen))

    for tier, model in re.findall(r"ryzen\s*([3579])\b(?:[- ]+(\d{4}))?", s, re.I):
        found.append(by_gen(RYZEN[tier], int(model[0]) if model else 1))

    return min(found, default=None)


def get_cpu(arg):
    
    score = cpu_score(arg)
    print(f"Processor: {arg}")
    print(f"Score = {score}")
