from __future__ import annotations

"""
expr_translator.py
------------------
将 DSL 里的简单表达式翻译为合法的 Java 表达式字符串。

覆盖范围（按本系统 M2/M3 DSL 实际用到的模式）：

  M2 Precondition / Postcondition（裸字段名，变量名由调用方传入）
  ─────────────────────────────────────────────────────────
  · status == SomeEnum.VARIANT        → var.getStatus() == SomeEnum.VARIANT
  · field >= 0                        → var.getField() >= 0
  · field != null                     → var.getField() != null
  · condA && condB                    → (translatedA) && (translatedB)

  M3 Rule Expression（带对象前缀，如 order.field）
  ─────────────────────────────────────────────────────────
  · order.field > 100 ? order.field * 0.1 : 0
      1. 对象前缀归一化：order. → input.  (input_var 传入)
      2. 字段访问重写：  input.field → input.getField()
      3. BigDecimal 乘法：a.getField() * 0.1
             → a.getField().multiply(new BigDecimal("0.1"))
      4. BigDecimal 数字字面量：0 → BigDecimal.ZERO

不覆盖：
  · 嵌套三目表达式
  · 方法链调用
  · 复杂 AST 级翻译（留给后续阶段）
"""

import re


# ---------------------------------------------------------------------------
# BigDecimal 字面量工具
# ---------------------------------------------------------------------------

_BIGDECIMAL_SMALL_CONSTS: dict[str, str] = {
    "0": "BigDecimal.ZERO",
    "1": "BigDecimal.ONE",
    "10": "BigDecimal.TEN",
}


def _to_bigdecimal_literal(token: str) -> str:
    """将数值字符串包装为 BigDecimal 字面量。"""
    token = token.strip()
    if token in _BIGDECIMAL_SMALL_CONSTS:
        return _BIGDECIMAL_SMALL_CONSTS[token]
    try:
        float(token)
        return f'new BigDecimal("{token}")'
    except ValueError:
        return token  # 不是数字，原样返回


# ---------------------------------------------------------------------------
# 对象前缀归一化：order.field → input.field
# ---------------------------------------------------------------------------

def _normalize_obj_prefix(expr: str, input_var: str) -> str:
    """
    将 DSL 表达式中小驼峰对象前缀（如 `order.`）统一替换为 `input_var.`。
    只替换首字母小写的标识符前缀，不影响类名（如 BigDecimal.ZERO）。
    """
    return re.sub(
        r"\b([a-z][a-zA-Z0-9]*)\.",
        lambda m: f"{input_var}.",
        expr,
    )


# ---------------------------------------------------------------------------
# 字段访问重写：obj.field → obj.getField()
# ---------------------------------------------------------------------------

_FIELD_ACCESS_RE = re.compile(
    r"\b([a-zA-Z_]\w*)\.([a-zA-Z_]\w*)\b"
    r"(?!\s*\()"  # 排除已经是方法调用的情况
)


def _rewrite_field_access(expr: str) -> str:
    """把 `obj.field` 重写为 `obj.getField()`，跳过已有括号的方法调用。"""

    def replacer(m: re.Match) -> str:
        obj = m.group(1)
        field = m.group(2)
        getter = f"get{field[0].upper()}{field[1:]}()"
        return f"{obj}.{getter}"

    return _FIELD_ACCESS_RE.sub(replacer, expr)


# ---------------------------------------------------------------------------
# BigDecimal 乘法重写（正确顺序：先拆操作数，再分别处理，最后组合）
# ---------------------------------------------------------------------------

def _try_bigdecimal_multiply(expr: str, input_var: str) -> str | None:
    """
    尝试将 `a * b` 翻译为 `a.multiply(b)` 形式（BigDecimal 上下文）。

    处理步骤：
      1. 以 `*` 为分割点拆出左右操作数（仅处理简单单次乘法）
      2. 左操作数：归一化前缀 + 字段访问重写
      3. 右操作数：若为数值字面量则包装为 BigDecimal，否则归一化 + 字段重写
      4. 组合为 left.multiply(right)

    若表达式不含 `*` 或无法安全拆分，返回 None。
    """
    if "*" not in expr:
        return None

    # 在顶层（括号深度 = 0）找 *
    depth = 0
    star_pos = -1
    for i, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "*" and depth == 0:
            if star_pos != -1:
                # 超过一个 * → 放弃（不支持 a*b*c）
                return None
            star_pos = i

    if star_pos == -1:
        return None

    left_raw = expr[:star_pos].strip()
    right_raw = expr[star_pos + 1:].strip()

    # 处理左操作数：归一化前缀 → 字段访问重写
    left = _rewrite_field_access(_normalize_obj_prefix(left_raw, input_var))

    # 处理右操作数：优先尝试作为数值字面量包装
    right_stripped = right_raw.strip()
    try:
        float(right_stripped)
        right = _to_bigdecimal_literal(right_stripped)
    except ValueError:
        right = _rewrite_field_access(_normalize_obj_prefix(right_raw, input_var))

    return f"{left}.multiply({right})"


# ---------------------------------------------------------------------------
# M3 Rule Expression 翻译（公共入口）
# ---------------------------------------------------------------------------

def translate_rule_expression(
    expr: str,
    output_type: str,
    input_var: str = "input",
) -> str | None:
    """
    将 M3 Rule Expression 翻译为 Java 表达式。

    返回可以直接放入 `return ...;` 的字符串，或 None（表示无法翻译，调用方降级为注释）。
    """
    expr = expr.strip()
    if "IF " in expr.upper() or "THEN" in expr.upper():
        return None
        
    is_bigdecimal = (output_type == "BigDecimal")

    # 尝试解析三目表达式 condition ? then : else
    ternary = _split_ternary(expr)
    if ternary:
        cond_raw, then_raw, else_raw = ternary
        cond_java = _translate_rule_condition(cond_raw.strip(), input_var)
        then_java = _translate_rule_value(then_raw.strip(), is_bigdecimal, input_var)
        else_java = _translate_rule_value(else_raw.strip(), is_bigdecimal, input_var)
        return f"{cond_java} ? {then_java} : {else_java}"

    # 非三目：直接翻译为值表达式
    return _translate_rule_value(expr, is_bigdecimal, input_var)


def _split_ternary(expr: str) -> tuple[str, str, str] | None:
    """将 `condition ? then : else` 拆分为三元组（仅处理最外层）。"""
    depth = 0
    q_pos = e_pos = -1
    for i, ch in enumerate(expr):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "?" and depth == 0 and q_pos == -1:
            q_pos = i
        elif ch == ":" and depth == 0 and q_pos != -1 and e_pos == -1:
            e_pos = i
    if q_pos == -1 or e_pos == -1:
        return None
    return expr[:q_pos], expr[q_pos + 1:e_pos], expr[e_pos + 1:]


def _translate_rule_condition(cond: str, input_var: str) -> str:
    """翻译三目表达式中的条件部分（带对象前缀），归一化后复用 _parse_comparison。"""
    cond = cond.strip()

    # 先归一化对象前缀，再做逻辑拆分
    for logical_op in ("&&", "||"):
        parts = _split_logical(cond, logical_op)
        if parts:
            translated = [f"({_translate_rule_condition(p.strip(), input_var)})" for p in parts]
            return f" {logical_op} ".join(translated)

    # 归一化前缀：order.totalAmount > 100 → input.totalAmount > 100
    cond = _normalize_obj_prefix(cond, input_var)

    # null 检查（含字段访问 input.field != null）
    m = re.match(r"^([\w.()]+)\s*(==|!=)\s*null$", cond)
    if m:
        lhs = _rewrite_field_access(m.group(1))
        return f"{lhs} {m.group(2)} null"

    # 字段比较（input.totalAmount > 100）
    m = re.match(r"^([\w.()]+)\s*(>=|<=|!=|==|>|<)\s*(.+)$", cond)
    if m:
        lhs = _rewrite_field_access(m.group(1).strip())
        op = m.group(2)
        rhs = m.group(3).strip()
        # 若 rhs 是纯数字且 op 是大小比较，使用 compareTo（适配 BigDecimal 字段）
        if op not in ("==", "!="):
            try:
                float(rhs)
                rhs_bd = _to_bigdecimal_literal(rhs)
                return f"{lhs}.compareTo({rhs_bd}) {op} 0"
            except ValueError:
                pass
        return f"{lhs} {op} {rhs}"

    # fallback
    return _rewrite_field_access(cond)


def _translate_rule_value(expr: str, is_bigdecimal: bool, input_var: str) -> str:
    """翻译值表达式（三目的 then/else 分支，或普通规则表达式）。"""
    expr = expr.strip()

    if is_bigdecimal:
        # 尝试 BigDecimal 乘法（先于其他处理）
        multiply_result = _try_bigdecimal_multiply(expr, input_var)
        if multiply_result:
            return multiply_result

        # 纯数字字面量
        try:
            float(expr)
            return _to_bigdecimal_literal(expr)
        except ValueError:
            pass

    # 通用路径：归一化前缀 + 字段访问重写
    return _rewrite_field_access(_normalize_obj_prefix(expr, input_var))


# ---------------------------------------------------------------------------
# M2 Condition / Postcondition 翻译（公共入口，裸字段名）
# ---------------------------------------------------------------------------

_NULL_CHECK_RE = re.compile(r"^(\w+)\s*(==|!=)\s*null$")
_FIELD_CMP_RE = re.compile(r"^(\w+)\s*(>=|<=|!=|==|>|<)\s*(.+)$")

# 可与整数直接比较的 Java 类型（非 BigDecimal）
_NUMERIC_DIRECT_TYPES = {"int", "Integer", "long", "Long", "double", "Double",
                         "float", "Float", "short", "Short", "byte", "Byte"}


def _compareTo_expr(getter: str, op: str, rhs: str, rhs_as_bigdecimal: bool) -> str:
    """将 BigDecimal 字段的比较翻译为 compareTo 形式。"""
    if rhs_as_bigdecimal:
        rhs_java = _to_bigdecimal_literal(rhs)
    else:
        rhs_java = rhs
    return f"{getter}.compareTo({rhs_java}) {op} 0"


def translate_condition(
    variable_name: str,
    condition: str,
    attributes: dict[str, str] | None = None,
) -> str:
    """
    将 M2 precondition DSL 表达式（裸字段名）翻译为 Java boolean 表达式。

    attributes: entity 的字段类型字典，用于 BigDecimal 类型感知（可选）。
    支持：
      status == EnumType.VALUE   → variable.getStatus() == EnumType.VALUE
      field >= 0                 → variable.getField() >= 0  (非 BigDecimal)
      bigDecimalField > 0        → variable.getField().compareTo(BigDecimal.ZERO) > 0
      field != null              → variable.getField() != null
      condA && condB             → (translatedA) && (translatedB)
    """
    condition = condition.strip()

    # 拆逻辑运算符（顶层）
    for logical_op in ("&&", "||"):
        parts = _split_logical(condition, logical_op)
        if parts:
            translated = [f"({translate_condition(variable_name, p.strip(), attributes)})" for p in parts]
            return f" {logical_op} ".join(translated)

    # null 检查
    m = _NULL_CHECK_RE.match(condition)
    if m:
        field, op = m.group(1), m.group(2)
        getter = _field_to_getter(variable_name, field)
        return f"{getter} {op} null"

    # 字段比较
    m = _FIELD_CMP_RE.match(condition)
    if m:
        field, op, rhs = m.group(1), m.group(2), m.group(3).strip()
        getter = _field_to_getter(variable_name, field)
        # BigDecimal 不能直接用比较运算符，需要 compareTo
        field_type = (attributes or {}).get(field, "")
        if field_type == "BigDecimal" and op not in ("==", "!="):
            try:
                float(rhs)  # rhs 是数字字面量
                return _compareTo_expr(getter, op, rhs, rhs_as_bigdecimal=True)
            except ValueError:
                return _compareTo_expr(getter, op, rhs, rhs_as_bigdecimal=False)
        return f"{getter} {op} {rhs}"

    # fallback
    return condition


def translate_postcondition(condition: str, target_entity: "EntityModel") -> str:  # type: ignore[name-defined]
    """
    将 M2 postcondition DSL 表达式翻译为 Java 赋值语句。

    支持：
      status == SomeEnum.VALUE   → target.setStatus(SomeEnum.VALUE);
      field == value             → target.setField(value);
      field = value              → target.setField(value);
    其余降级为注释。
    """
    condition = condition.strip()

    # status == ...（特化）
    if "status ==" in condition and target_entity.lifecycle.states:
        status_value = condition.split("status ==", 1)[1].strip()
        return f"target.setStatus({status_value});"

    # field == value → setter
    m = re.match(r"^(\w+)\s*==\s*(.+)$", condition)
    if m:
        field, value = m.group(1).strip(), m.group(2).strip()
        setter = f"set{field[0].upper()}{field[1:]}"
        return f"target.{setter}({value});"

    # field = value → setter
    m = re.match(r"^(\w+)\s*=\s*(.+)$", condition)
    if m:
        field, value = m.group(1).strip(), m.group(2).strip()
        setter = f"set{field[0].upper()}{field[1:]}"
        return f"target.{setter}({value});"

    return f"// TODO: enforce postcondition: {condition}"


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------

def _field_to_getter(variable_name: str, field_name: str) -> str:
    """将裸字段名转为 variable.getField() 形式。"""
    getter = f"get{field_name[0].upper()}{field_name[1:]}()"
    return f"{variable_name}.{getter}"


def _split_logical(condition: str, op: str) -> list[str] | None:
    """在顶层（括号深度=0）按逻辑运算符拆分，未找到返回 None。"""
    depth = 0
    parts: list[str] = []
    current_start = 0
    op_len = len(op)
    i = 0
    found = False
    while i < len(condition):
        if condition[i] in "([":
            depth += 1
        elif condition[i] in ")]":
            depth -= 1
        elif depth == 0 and condition[i:i + op_len] == op:
            parts.append(condition[current_start:i])
            current_start = i + op_len
            i += op_len - 1
            found = True
        i += 1
    if not found:
        return None
    parts.append(condition[current_start:])
    return parts
