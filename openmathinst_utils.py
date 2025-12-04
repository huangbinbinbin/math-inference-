# openmathinst_utils.py
import re, math
from fractions import Fraction
from sympy import sympify, simplify
from sympy.core.sympify import SympifyError

BOXED_RE = re.compile(r"\\boxed\{([^{}]+)\}")
THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", flags=re.DOTALL | re.IGNORECASE)

def _strip_think(t: str) -> str:
    if not t:
        return ""
    # 去掉 <think>…</think> 或未闭合的 <think>
    t = THINK_BLOCK_RE.sub("", t)
    t = re.sub(r"<think>.*", "", t, flags=re.DOTALL | re.IGNORECASE)
    return t.strip()

def _normalize_string(s: str) -> str:
    if s is None:
        return ""
    s = s.strip()
    if s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()
    s = s.replace(",", "")
    s = s.replace(" ", "")
    s = s.replace(r"\,", "").replace(r"\!", "")
    return s

def _latex_to_sympy(x: str) -> str:
    if not x:
        return x
    x = x.replace(r"\cdot", "*")
    x = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", x)
    x = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", x)
    x = x.replace("^", "**")
    return x

def _try_sympy_equal(a: str, b: str) -> bool:
    try:
        aa = _latex_to_sympy(_normalize_string(a))
        bb = _latex_to_sympy(_normalize_string(b))
        A = sympify(aa)
        B = sympify(bb)
        return simplify(A - B) == 0
    except SympifyError:
        return False
    except Exception:
        return False

def _strict_equal(a: str, b: str) -> bool:
    return _normalize_string(a) == _normalize_string(b)

def extract_answer(text: str) -> str:
    """
    从模型输出中抽取最终答案：
    1) 优先 \boxed{...}
    2) 其次 Final answer:/Answer:/答案：
    3) 兜底：取末行看起来像结果的表达式
    """
    if not text:
        return ""
    t = _strip_think(text)

    m = BOXED_RE.findall(t)
    if m:
        return m[-1].strip()

    patterns = [
        r"(?i)final\s*answer\s*[:：]\s*(.+)",
        r"(?i)answer\s*[:：]\s*(.+)",
        r"答案\s*[:：]\s*(.+)",
        r"(?i)result\s*[:：]\s*(.+)",
        r"^####\s*(.+)$",
    ]
    for pat in patterns:
        mm = re.findall(pat, t.strip(), flags=re.MULTILINE)
        if mm:
            cand = mm[-1].strip()
            cand = cand.splitlines()[0].strip()
            return cand

    lines = [ln.strip() for ln in t.strip().splitlines() if ln.strip()]
    if lines:
        last = lines[-1]
        mm = re.findall(r"(-?\d+(?:\.\d+)?(?:/\d+)?|\\sqrt\{\d+\}|[A-Za-z0-9\+\-\*/\^\(\)\s]+)", last)
        if mm:
            return mm[-1].strip()

    return t.strip()

def extract_expected_answer_from_sample(sample: dict) -> str:
    """从数据样本中抽取标准答案：优先 sample['answer']，否则从 solution 的 \\boxed{...}。"""
    if "answer" in sample and sample["answer"]:
        return sample["answer"]
    sol = sample.get("solution", "") or ""
    m = BOXED_RE.findall(sol)
    if m:
        return m[-1].strip()
    # 兜底：从 solution 末尾大致抽取
    return extract_answer(sol)

def math_equal(a: str, b: str) -> bool:
    """判断两个答案是否等价（严格匹配 → SymPy 等价 → 数值近似）"""
    if not b:
        return False
    if _strict_equal(a, b):
        return True
    if _try_sympy_equal(a, b):
        return True
    try:
        p = _normalize_string(a)
        g = _normalize_string(b)
        def to_num(x):
            if "/" in x:
                return float(Fraction(x))
            return float(x)
        return math.isclose(to_num(p), to_num(g), rel_tol=1e-9, abs_tol=1e-9)
    except Exception:
        return False
