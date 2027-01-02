"""Shared checks for explicit review decisions. Never infer approval from a drawing."""
import re
import unicodedata


def check_note(note, minimum=8):
    normalized = unicodedata.normalize('NFKC', note).strip()
    compact = re.sub(r'\s+', '', normalized)
    if len(compact) < minimum or len(set(compact)) < 5:
        raise ValueError('须记录具体复核观察')
    if (re.search(r'不通过|未通过|未达标|不合格|未合格|拒绝|驳回|未复核|复核失败|未完成复核|'
                  r'(?:禁止|不得|不能|不予|暂缓|暂不)(?:放行|交付)|待复核|实际观察记录|替换为|'
                  r'请填写|填写实际|尚未解决|仍有(?:漏标|漏线|重线|压线|干涉)', compact) or
            re.search(r'\b(fail(?:ed)?|reject(?:ed)?|blocked|not\s+(?:approved|reviewed)|'
                      r'do\s+not\s+(?:release|deliver)|todo)\b', normalized, re.I)):
        raise ValueError('签注含未通过结论或占位文字，请记录问题并重新复核')
