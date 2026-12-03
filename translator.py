import os
import re
import struct
import sys
from typing import Any

from isa import (
    OP_ADC,
    OP_ADD,
    OP_ADD_M,
    OP_ADD_MM,
    OP_ADDI,
    OP_ADDX,
    OP_ADDXD,
    OP_AND,
    OP_AND_M,
    OP_CALL,
    OP_CMP,
    OP_CMP_M,
    OP_CMPI,
    OP_CMPX,
    OP_DI,
    OP_DIV,
    OP_EI,
    OP_HALT,
    OP_IN,
    OP_IRET,
    OP_JG,
    OP_JGE,
    OP_JL,
    OP_JLE,
    OP_JMP,
    OP_JNZ,
    OP_JZ,
    OP_LD,
    OP_LD_IND,
    OP_LDI,
    OP_LDX,
    OP_LDXD,
    OP_LOOP,
    OP_MFSR,
    OP_MOD,
    OP_MOV,
    OP_MTSR,
    OP_MUL,
    OP_MUL_M,
    OP_NOP,
    OP_NOT,
    OP_OR,
    OP_OR_M,
    OP_OUT,
    OP_POLY,
    OP_POP,
    OP_POPALL,
    OP_PUSH,
    OP_PUSHALL,
    OP_RET,
    OP_SAR,
    OP_SBC,
    OP_SHL,
    OP_SHR,
    OP_ST,
    OP_ST_IND,
    OP_STX,
    OP_STXD,
    OP_SUB,
    OP_SUB_M,
    OP_SUB_MM,
    OP_SUBI,
    OP_XOR,
    OP_XOR_M,
    PORT_IN,
    SR_FLAGS,
    SR_SP,
    WORD_BYTES,
    enc_i,
    enc_j,
    enc_m,
    enc_r,
    enc_r3,
    enc_r_disp,
)

MNEMONICS = {
    OP_NOP: "NOP",
    OP_HALT: "HALT",
    OP_LDI: "LDI",
    OP_LD: "LD",
    OP_LD_IND: "LD_IND",
    OP_ST: "ST",
    OP_ST_IND: "ST_IND",
    OP_ADD: "ADD",
    OP_SUB: "SUB",
    OP_MUL: "MUL",
    OP_DIV: "DIV",
    OP_MOD: "MOD",
    OP_ADDI: "ADDI",
    OP_SUBI: "SUBI",
    OP_CMP: "CMP",
    OP_CMPI: "CMPI",
    OP_ADC: "ADC",
    OP_SBC: "SBC",
    OP_MOV: "MOV",
    OP_PUSH: "PUSH",
    OP_POP: "POP",
    OP_JMP: "JMP",
    OP_JZ: "JZ",
    OP_JNZ: "JNZ",
    OP_JL: "JL",
    OP_JG: "JG",
    OP_JLE: "JLE",
    OP_JGE: "JGE",
    OP_CALL: "CALL",
    OP_RET: "RET",
    OP_OUT: "OUT",
    OP_IN: "IN",
    OP_AND: "AND",
    OP_OR: "OR",
    OP_XOR: "XOR",
    OP_NOT: "NOT",
    OP_POLY: "POLY",
    OP_EI: "EI",
    OP_DI: "DI",
    OP_IRET: "IRET",
    OP_ADD_M: "ADD_M",
    OP_ADD_MM: "ADD_MM",
    OP_SUB_M: "SUB_M",
    OP_SUB_MM: "SUB_MM",
    OP_MUL_M: "MUL_M",
    OP_CMP_M: "CMP_M",
    OP_AND_M: "AND_M",
    OP_OR_M: "OR_M",
    OP_XOR_M: "XOR_M",
    OP_LDX: "LDX",
    OP_STX: "STX",
    OP_ADDX: "ADDX",
    OP_CMPX: "CMPX",
    OP_LDXD: "LDXD",
    OP_STXD: "STXD",
    OP_ADDXD: "ADDXD",
    OP_SHL: "SHL",
    OP_SHR: "SHR",
    OP_SAR: "SAR",
    OP_LOOP: "LOOP",
    OP_PUSHALL: "PUSHALL",
    OP_POPALL: "POPALL",
    OP_MFSR: "MFSR",
    OP_MTSR: "MTSR",
}

VECTOR_WORDS = 2

IMM_MIN = -0x80000
IMM_MAX = 0x7FFFF

STDLIB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "lib", "stdlib.lisp"
)


class StrLit(str):
    pass


def tokenize(source: str) -> list[str]:
    source = re.sub(r";.*", "", source)
    pattern = re.compile(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+')
    return pattern.findall(source)


def unescape(s: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            out.append(
                {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}.get(nxt, nxt)
            )
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def parse(tokens: list[str]) -> Any:
    if not tokens:
        raise SyntaxError("Неожиданный конец")
    tok = tokens.pop(0)
    if tok == "(":
        lst: list[Any] = []
        while tokens and tokens[0] != ")":
            lst.append(parse(tokens))
        if not tokens:
            raise SyntaxError("Не закрыта скобка")
        tokens.pop(0)
        return lst
    if tok == ")":
        raise SyntaxError("Лишняя закрывающая скобка")
    if tok.startswith('"'):
        return StrLit(unescape(tok[1:-1]))
    try:
        return int(tok)
    except ValueError:
        return tok


def parse_program(source: str) -> list[Any]:
    tokens = tokenize(source)
    ast: list[Any] = []
    while tokens:
        ast.append(parse(tokens))
    return ast


def ast_to_string(ast: Any) -> str:
    if isinstance(ast, StrLit):
        return (
            '"'
            + (ast.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n"))
            + '"'
        )
    if isinstance(ast, list):
        return "(" + " ".join(ast_to_string(x) for x in ast) + ")"
    if isinstance(ast, str):
        return ast
    return str(ast)


def is_defun(expr: Any) -> bool:
    return isinstance(expr, list) and bool(expr) and expr[0] == "defun"


def merge_programs(base: list[Any], user: list[Any]) -> list[Any]:
    user_defs = {e[1] for e in user if is_defun(e)}
    merged = [e for e in base if not (is_defun(e) and e[1] in user_defs)]
    return merged + user


class CodeGen:
    def __init__(self) -> None:
        self.code: list[int] = [0] * VECTOR_WORDS
        self.data: list[int] = []
        self.vars: dict[str, int] = {}
        self.strings: dict[str, int] = {}
        self.literals: dict[int, int] = {}
        self.labels: dict[str, int] = {}
        self.funcs: dict[str, tuple[list[str], list[Any]]] = {}
        self.pending_calls: list[tuple[int, str]] = []
        self.vectors: dict[Any, str] = {}
        self.handlers: set[str] = set()
        self.param_slots: dict[str, int] = {}
        self.active_loops: list[tuple[dict[str, int], int | None, list[str]]] = []
        self.loop_tag: int = 0
        self.current_func: str | None = None
        self.func_loop_cells: dict[str, list[int]] = {}
        self.loop_cursor: dict[str, int] = {}
        self.data_base: int = 0x0100
        self.entry: int = VECTOR_WORDS * WORD_BYTES

    def alloc(self, n: int = 1) -> int:
        addr = self.data_base + len(self.data) * WORD_BYTES
        self.data.extend([0] * n)
        return addr

    def add_string(self, s: str) -> int:
        if s not in self.strings:
            addr = self.data_base + len(self.data) * WORD_BYTES
            self.strings[s] = addr
            for ch in s:
                self.data.append(ord(ch) & 0xFFFFFFFF)
            self.data.append(0)
        return self.strings[s]

    def add_var(self, name: str) -> int:
        if name not in self.vars:
            self.vars[name] = self.alloc(1)
        return self.vars[name]

    def add_literal(self, value: int) -> int:
        if value not in self.literals:
            self.literals[value] = self.alloc(1)
            idx = (self.literals[value] - self.data_base) // WORD_BYTES
            self.data[idx] = value & 0xFFFFFFFF
        return self.literals[value]

    def lookup(self, name: str) -> int:
        for scope, _, _ in reversed(self.active_loops):
            if name in scope:
                return scope[name]
        if name in self.param_slots:
            return self.param_slots[name]
        return self.add_var(name)

    def bind_loop_var(self, kind: str, name: str) -> int:
        key = self.current_func or ""
        cells = self.func_loop_cells.get(key, [])
        index = self.loop_cursor.get(key, 0)
        if index < len(cells):
            self.loop_cursor[key] = index + 1
            return cells[index]
        self.loop_tag += 1
        return self.add_var(f"__{kind}{self.loop_tag}${name}")

    def count_loop_cells(self, expr: Any) -> int:
        if not isinstance(expr, list) or not expr:
            return 0
        if expr[0] == "defun":
            return 0
        total = 0
        if expr[0] == "for":
            total += 1
            for bound in expr[2:4]:
                total += self.count_loop_cells(bound)
            start = 4
        elif expr[0] == "loop" and isinstance(expr[1], list):
            total += len(expr[1])
            for binding in expr[1]:
                if isinstance(binding, list) and len(binding) == 2:
                    total += self.count_loop_cells(binding[1])
            start = 2
        else:
            start = 1
        for sub in expr[start:]:
            total += self.count_loop_cells(sub)
        return total

    def scan_recur(self, expr: Any) -> bool:
        if not isinstance(expr, list) or not expr:
            return False
        if expr[0] == "recur":
            return True
        if expr[0] in ("loop", "for"):
            return False
        return any(self.scan_recur(e) for e in expr[1:])

    def check_tail(self, expr: Any) -> None:
        if not isinstance(expr, list) or not expr:
            if self.scan_recur(expr):
                raise SyntaxError("recur: только в хвостовой позиции тела loop")
            return
        op = expr[0]
        if op == "recur":
            return
        if op == "do":
            body = expr[1:]
            for stmt in body[:-1]:
                if self.scan_recur(stmt):
                    raise SyntaxError("recur: только в хвостовой позиции тела loop")
            if body:
                self.check_tail(body[-1])
            return
        if op == "if":
            if self.scan_recur(expr[1]):
                raise SyntaxError("recur: только в хвостовой позиции тела loop")
            self.check_tail(expr[2])
            if len(expr) > 3:
                self.check_tail(expr[3])
            return
        if self.scan_recur(expr):
            raise SyntaxError("recur: только в хвостовой позиции тела loop")

    def check_tail_body(self, body: list[Any]) -> None:
        for stmt in body[:-1]:
            if self.scan_recur(stmt):
                raise SyntaxError("recur: только в хвостовой позиции тела loop")
        if body:
            self.check_tail(body[-1])

    def compile_tail(self, expr: Any) -> None:
        if not isinstance(expr, list) or not expr:
            self.compile_expr(expr, 0)
            return
        op = expr[0]
        if op == "recur":
            if not self.active_loops:
                raise SyntaxError("recur: вне loop")
            _, start, params = self.active_loops[-1]
            if start is None:
                raise SyntaxError("recur: недоступен в for")
            scope = self.active_loops[-1][0]
            args = expr[1:]
            if len(args) != len(params):
                raise SyntaxError(
                    f"recur: ожидается {len(params)} аргументов, получено {len(args)}"
                )
            for arg in args:
                self.compile_expr(arg, 0)
                self.emit(enc_r(OP_PUSH, 0, 0))
            for name in reversed(params):
                self.emit(enc_r(OP_POP, 0, 0))
                self.emit(enc_m(OP_ST, 0, scope[name]))
            self.emit(enc_j(OP_JMP, start))
            return
        if op == "do":
            body = expr[1:]
            if not body:
                self.emit(enc_i(OP_LDI, 0, 0))
                return
            for stmt in body[:-1]:
                self.compile_expr(stmt, 0)
            self.compile_tail(body[-1])
            return
        if op == "if":
            self.compile_expr(expr[1], 0)
            self.emit(enc_i(OP_CMPI, 0, 0))
            jz_else = self.emit(enc_j(OP_JZ, 0))
            self.compile_tail(expr[2])
            jmp_end = self.emit(enc_j(OP_JMP, 0))
            self.patch(jz_else, self.here())
            self.compile_tail(expr[3] if len(expr) > 3 else 0)
            self.patch(jmp_end, self.here())
            return
        self.compile_expr(expr, 0)

    def emit(self, word: int) -> int:
        self.code.append(word)
        return len(self.code) - 1

    def here(self) -> int:
        return len(self.code) * WORD_BYTES

    def patch(self, idx: int, target: int) -> None:
        op = self.code[idx] & 0xFF000000
        self.code[idx] = op | (target & 0xFFFFFF)

    def emit_addr(self, target: int, addr: int) -> None:
        if IMM_MIN <= addr <= IMM_MAX:
            self.emit(enc_i(OP_LDI, target, addr))
        else:
            self.emit(enc_m(OP_LD, target, self.add_literal(addr)))

    def is_atom(self, expr: Any) -> bool:
        return isinstance(expr, (int, str, StrLit)) and not isinstance(expr, bool)

    def atom_addr(self, atom: Any) -> int | None:
        if isinstance(atom, StrLit):
            return self.add_string(atom)
        if isinstance(atom, str):
            return self.lookup(atom)
        return None

    def emit_atom(self, reg: int, atom: Any) -> None:
        if isinstance(atom, bool):
            self.emit(enc_i(OP_LDI, reg, 1 if atom else 0))
        elif isinstance(atom, int):
            if IMM_MIN <= atom <= IMM_MAX:
                self.emit(enc_i(OP_LDI, reg, atom))
            else:
                self.emit(enc_m(OP_LD, reg, self.add_literal(atom)))
        else:
            addr = self.atom_addr(atom)
            if addr is None:
                raise SyntaxError(f"Не атом: {atom!r}")
            self.emit(enc_m(OP_LD, reg, addr))

    def compile_value(self, expr: Any, target: int) -> None:
        if self.is_atom(expr):
            self.emit_atom(target, expr)
            return
        self.compile_expr(expr, 0)
        if target != 0:
            self.emit(enc_r(OP_MOV, target, 0))

    @staticmethod
    def pow2_shift(value: int) -> int | None:
        if value > 1 and value & (value - 1) == 0:
            return value.bit_length() - 1
        return None

    def emit_binop(self, op: str, args: list[Any], target: int) -> None:
        reg_ops = {
            "+": OP_ADD,
            "-": OP_SUB,
            "*": OP_MUL,
            "/": OP_DIV,
            "%": OP_MOD,
            "adc": OP_ADC,
            "sbc": OP_SBC,
            "bit-and": OP_AND,
            "bit-or": OP_OR,
            "bit-xor": OP_XOR,
        }
        mem_ops = {
            "+": OP_ADD_M,
            "-": OP_SUB_M,
            "*": OP_MUL_M,
            "bit-and": OP_AND_M,
            "bit-or": OP_OR_M,
            "bit-xor": OP_XOR_M,
        }
        imm_ops = {"+": OP_ADDI, "-": OP_SUBI}

        if op == "*" and len(args) == 2:
            for value, factor in ((args[0], args[1]), (args[1], args[0])):
                if isinstance(factor, int) and not isinstance(factor, bool):
                    shift = self.pow2_shift(factor)
                    if shift is not None:
                        self.compile_value(value, target)
                        self.emit(enc_i(OP_SHL, target, shift))
                        return

        self.compile_value(args[0], target)
        for arg in args[1:]:
            if self.is_atom(arg):
                if (
                    op in imm_ops
                    and isinstance(arg, int)
                    and not isinstance(arg, bool)
                    and IMM_MIN <= arg <= IMM_MAX
                ):
                    self.emit(enc_i(imm_ops[op], target, arg))
                    continue
                addr = self.atom_addr(arg)
                if addr is not None and op in mem_ops:
                    self.emit(enc_m(mem_ops[op], target, addr))
                    continue
                self.emit_atom(1, arg)
                self.emit(enc_r(reg_ops[op], target, 1))
            else:
                self.emit(enc_r(OP_PUSH, target, 0))
                self.compile_expr(arg, 0)
                self.emit(enc_r(OP_MOV, 1, 0))
                self.emit(enc_r(OP_POP, target, 0))
                self.emit(enc_r(reg_ops[op], target, 1))

    def match_disp(self, expr: Any) -> tuple[Any, int] | None:
        if not isinstance(expr, list) or len(expr) != 3 or expr[0] != "+":
            return None
        left, right = expr[1], expr[2]
        if (
            self.is_atom(left)
            and isinstance(right, int)
            and not isinstance(right, bool)
        ):
            return left, right
        if self.is_atom(right) and isinstance(left, int) and not isinstance(left, bool):
            return right, left
        return None

    def match_indexed(self, expr: Any) -> tuple[Any, Any, int] | None:
        if not isinstance(expr, list) or len(expr) != 3 or expr[0] != "+":
            return None
        left, right = expr[1], expr[2]
        for base, term in ((left, right), (right, left)):
            if isinstance(term, list) and len(term) == 3 and term[0] == "*":
                index, factor = term[1], term[2]
                if isinstance(index, int) and not isinstance(index, bool):
                    index, factor = factor, index
                if isinstance(factor, int) and not isinstance(factor, bool):
                    shift = self.pow2_shift(factor)
                    if shift is not None and self.is_atom(base) and self.is_atom(index):
                        return base, index, shift
        if self.is_atom(left) and self.is_atom(right):
            return left, right, 0
        return None

    def match_mm(self, addr: Any, value: Any) -> tuple[int, Any] | None:
        if not (isinstance(value, list) and len(value) == 3):
            return None
        if value[0] not in ("+", "-"):
            return None
        left, right = value[1], value[2]
        if not (isinstance(left, list) and len(left) == 2 and left[0] == "mem-get"):
            return None
        if left[1] != addr:
            return None
        if not (isinstance(right, list) and len(right) == 2 and right[0] == "mem-get"):
            return None
        op = OP_ADD_MM if value[0] == "+" else OP_SUB_MM
        return op, right[1]

    def compile(self, ast: list[Any]) -> tuple[list[int], list[int], int]:
        for expr in ast:
            if is_defun(expr):
                name = expr[1]
                params = expr[2] if len(expr) > 2 else []
                body = expr[3:]
                if name in self.funcs:
                    raise SyntaxError(f"Функция {name} определена дважды")
                self.funcs[name] = (params, body)
            elif (
                isinstance(expr, list)
                and len(expr) == 3
                and expr[0] == "interrupt-handler"
            ):
                self.handlers.add(expr[1])
                self.vectors[expr[2]] = expr[1]

        top_body = [e for e in ast if not is_defun(e)]
        self.func_loop_cells[""] = [
            self.alloc(1) for _ in range(self.count_loop_cells(top_body))
        ]
        for name, (_, body) in self.funcs.items():
            self.func_loop_cells[name] = [
                self.alloc(1) for _ in range(self.count_loop_cells(body))
            ]

        for expr in ast:
            if is_defun(expr):
                name = expr[1]
                params, body = self.funcs[name]
                self.labels[name] = self.here()
                self.compile_defun(name, params, body)

        self.entry = self.here()

        self.loop_cursor[""] = 0
        for expr in ast:
            if is_defun(expr):
                continue
            self.compile_expr(expr, 0)

        self.emit(enc_i(OP_HALT, 0, 0))

        for idx, name in self.pending_calls:
            if name not in self.labels:
                raise SyntaxError(f"Вызов неизвестной функции: {name}")
            self.patch(idx, self.labels[name])

        for vec, name in self.vectors.items():
            if not isinstance(vec, int) or not (0 <= vec < VECTOR_WORDS):
                raise SyntaxError(f"Некорректный вектор прерывания: {vec}")
            if name not in self.labels:
                raise SyntaxError(f"Неизвестный обработчик прерывания: {name}")
            self.code[vec] = self.labels[name]

        return self.code, self.data, self.entry

    def compile_defun(self, name: str, params: list[str], body: list[Any]) -> None:
        saved = self.param_slots
        self.param_slots = {p: self.add_var(f"{name}${p}") for p in params}
        saved_func = self.current_func
        self.current_func = name
        self.loop_cursor[name] = 0
        own_cells = self.func_loop_cells.get(name, [])
        if name in self.handlers:
            self.emit(enc_i(OP_PUSHALL, 0, 0))
        for cell in own_cells:
            self.emit(enc_m(OP_LD, 3, cell))
            self.emit(enc_r(OP_PUSH, 3, 0))
        for stmt in body:
            self.compile_expr(stmt, 0)
        if not body:
            self.emit(enc_i(OP_LDI, 0, 0))
        for cell in reversed(own_cells):
            self.emit(enc_r(OP_POP, 3, 0))
            self.emit(enc_m(OP_ST, 3, cell))
        if name in self.handlers:
            self.emit(enc_i(OP_POPALL, 0, 0))
            self.emit(enc_i(OP_IRET, 0, 0))
        else:
            self.emit(enc_j(OP_RET, 0))
        self.param_slots = saved
        self.current_func = saved_func

    def emit_call(self, name: str, args: list[Any]) -> None:
        params, _ = self.funcs[name]
        if len(params) > 4:
            raise SyntaxError(f"{name}: не более 4 параметров (соглашение о вызовах)")
        n = min(len(args), len(params))

        for p in params[:n]:
            self.emit(enc_m(OP_LD, 3, self.add_var(f"{name}${p}")))
            self.emit(enc_r(OP_PUSH, 3, 0))

        for a in args[:n]:
            self.compile_expr(a, 0)
            self.emit(enc_r(OP_PUSH, 0, 0))

        for i in reversed(range(n)):
            self.emit(enc_r(OP_POP, i, 0))

        for i, p in enumerate(params[:n]):
            self.emit(enc_m(OP_ST, i, self.add_var(f"{name}${p}")))

        idx = self.emit(enc_j(OP_CALL, 0))
        self.pending_calls.append((idx, name))

        for p in reversed(params[:n]):
            self.emit(enc_r(OP_POP, 3, 0))
            self.emit(enc_m(OP_ST, 3, self.add_var(f"{name}${p}")))

    def compile_expr(self, expr: Any, target: int = 0) -> None:
        if isinstance(expr, StrLit):
            self.emit_addr(target, self.add_string(expr))
            return

        if isinstance(expr, bool):
            self.emit(enc_i(OP_LDI, target, 1 if expr else 0))
            return

        if isinstance(expr, int):
            if IMM_MIN <= expr <= IMM_MAX:
                self.emit(enc_i(OP_LDI, target, expr))
            else:
                self.emit(enc_m(OP_LD, target, self.add_literal(expr)))
            return

        if isinstance(expr, str):
            self.emit(enc_m(OP_LD, target, self.lookup(expr)))
            return

        if not isinstance(expr, list) or not expr:
            self.emit(enc_i(OP_LDI, target, 0))
            return

        op = expr[0]

        if op == "defun":
            return

        if op == "interrupt-handler":
            return

        if op == "ei":
            self.emit(enc_i(OP_EI, 0, 0))
            return

        if op == "di":
            self.emit(enc_i(OP_DI, 0, 0))
            return

        if op == "iret":
            self.emit(enc_i(OP_IRET, 0, 0))
            return

        if op == "setq":
            name = expr[1]
            self.compile_expr(expr[2], 0)
            self.emit(enc_m(OP_ST, 0, self.lookup(name)))
            return

        if op == "if":
            cond = expr[1]
            then = expr[2]
            else_ = expr[3] if len(expr) > 3 else 0
            self.compile_expr(cond, 0)
            self.emit(enc_i(OP_CMPI, 0, 0))
            jz_else = self.emit(enc_j(OP_JZ, 0))
            self.compile_expr(then, 0)
            jmp_end = self.emit(enc_j(OP_JMP, 0))
            self.patch(jz_else, self.here())
            self.compile_expr(else_, 0)
            self.patch(jmp_end, self.here())
            return

        if op == "do":
            if len(expr) == 1:
                self.emit(enc_i(OP_LDI, 0, 0))
            for e in expr[1:]:
                self.compile_expr(e, 0)
            return

        if op == "for":
            if len(expr) < 4 or not isinstance(expr[1], str):
                raise SyntaxError(
                    "for: ожидается (for var from to) или (for var from to body...)"
                )
            name = expr[1]
            body = expr[4:]
            if self.scan_recur(body):
                raise SyntaxError("recur: только в хвостовой позиции тела loop")
            slot = self.bind_loop_var("for", name)
            self.compile_expr(expr[2], 0)
            self.emit(enc_m(OP_ST, 0, slot))
            self.emit(enc_r(OP_PUSH, 0, 0))
            self.compile_expr(expr[3], 0)
            self.emit(enc_r(OP_MOV, 2, 0))
            self.emit(enc_r(OP_POP, 0, 0))
            self.emit(enc_r(OP_MOV, 1, 0))
            self.emit(enc_r(OP_MOV, 0, 2))
            self.emit(enc_r(OP_SUB, 0, 1))
            self.emit(enc_i(OP_CMPI, 0, 0))
            jle_end = self.emit(enc_j(OP_JLE, 0))
            self.emit(enc_r(OP_MOV, 2, 0))
            start = self.here()
            self.emit(enc_r(OP_PUSH, 2, 0))
            self.active_loops.append(({name: slot}, None, []))
            for stmt in body:
                self.compile_expr(stmt, 0)
            self.active_loops.pop()
            self.emit(enc_r(OP_POP, 2, 0))
            self.emit(enc_m(OP_LD, 0, slot))
            self.emit(enc_i(OP_ADDI, 0, 1))
            self.emit(enc_m(OP_ST, 0, slot))
            self.emit(enc_m(OP_LOOP, 2, start))
            self.patch(jle_end, self.here())
            self.emit(enc_i(OP_LDI, 0, 0))
            return

        if op == "loop":
            if len(expr) < 3:
                raise SyntaxError("loop: ожидается (loop ((name expr) ...) body...)")
            bindings = expr[1]
            if (
                not isinstance(bindings, list)
                or any(
                    not isinstance(b, list) or len(b) != 2 or not isinstance(b[0], str)
                    for b in bindings
                )
                or len({b[0] for b in bindings}) != len(bindings)
            ):
                raise SyntaxError(
                    "loop: ожидается список (name expr) с уникальными именами"
                )
            body = expr[2:]
            if not body:
                raise SyntaxError("loop: нужно хотя бы одно выражение тела")
            self.check_tail_body(body)
            scope = {b[0]: self.bind_loop_var("loop", b[0]) for b in bindings}
            for bname, binit in bindings:
                self.compile_expr(binit, 0)
                self.emit(enc_m(OP_ST, 0, scope[bname]))
            params = [b[0] for b in bindings]
            start = self.here()
            self.active_loops.append((scope, start, params))
            for stmt in body[:-1]:
                self.compile_expr(stmt, 0)
            self.compile_tail(body[-1])
            self.active_loops.pop()
            return

        if op == "recur":
            raise SyntaxError("recur: только в хвостовой позиции тела loop")

        if op == "and":
            if len(expr) == 1:
                self.emit(enc_i(OP_LDI, 0, 1))
                return
            end_jumps = []
            for i in range(1, len(expr)):
                self.compile_expr(expr[i], 0)
                if i < len(expr) - 1:
                    self.emit(enc_i(OP_CMPI, 0, 0))
                    end_jumps.append(self.emit(enc_j(OP_JZ, 0)))
            for j in end_jumps:
                self.patch(j, self.here())
            return

        if op == "or":
            if len(expr) == 1:
                self.emit(enc_i(OP_LDI, 0, 0))
                return
            end_jumps = []
            for i in range(1, len(expr)):
                self.compile_expr(expr[i], 0)
                if i < len(expr) - 1:
                    self.emit(enc_i(OP_CMPI, 0, 0))
                    end_jumps.append(self.emit(enc_j(OP_JNZ, 0)))
            for j in end_jumps:
                self.patch(j, self.here())
            return

        if op == "not":
            self.compile_expr(expr[1], 0)
            self.emit(enc_i(OP_CMPI, 0, 0))
            self.emit(enc_i(OP_LDI, 1, 1))
            jz_true = self.emit(enc_j(OP_JZ, 0))
            self.emit(enc_i(OP_LDI, 1, 0))
            self.patch(jz_true, self.here())
            self.emit(enc_r(OP_MOV, 0, 1))
            return

        if op == "in":
            port = expr[1] if len(expr) > 1 else PORT_IN
            if not isinstance(port, int):
                raise SyntaxError("in: номер порта должен быть литералом")
            self.emit(enc_i(OP_IN, 0, port))
            return

        if op == "out":
            if len(expr) < 3:
                raise SyntaxError("out: ожидается (out порт значение)")
            port = expr[1]
            if not isinstance(port, int):
                raise SyntaxError("out: номер порта должен быть литералом")
            self.compile_expr(expr[2], 0)
            self.emit(enc_i(OP_OUT, 0, port))
            return

        if op == "mem-get":
            disp = self.match_disp(expr[1])
            if disp is not None:
                base, offset = disp
                self.emit_atom(0, base)
                self.emit(enc_r_disp(OP_LDXD, 0, 0, offset))
                return
            indexed = self.match_indexed(expr[1])
            if indexed is not None:
                base, index, shift = indexed
                self.emit_atom(0, base)
                self.emit_atom(1, index)
                if shift:
                    self.emit(enc_i(OP_SHL, 1, shift))
                self.emit(enc_r3(OP_LDX, 0, 0, 1))
                return
            self.compile_expr(expr[1], 0)
            self.emit(enc_r(OP_LD_IND, 0, 0))
            return

        if op == "mem-set":
            mm = self.match_mm(expr[1], expr[2])
            if mm is not None:
                mm_op, src_expr = mm
                self.compile_expr(expr[1], 0)
                self.emit(enc_r(OP_PUSH, 0, 0))
                self.compile_expr(src_expr, 0)
                self.emit(enc_r(OP_MOV, 3, 0))
                self.emit(enc_r(OP_POP, 2, 0))
                self.emit(enc_r(mm_op, 2, 3))
                return
            disp = self.match_disp(expr[1])
            if disp is not None:
                base, offset = disp
                self.compile_expr(expr[2], 0)
                self.emit(enc_r(OP_PUSH, 0, 0))
                self.emit_atom(2, base)
                self.emit(enc_r(OP_POP, 0, 0))
                self.emit(enc_r_disp(OP_STXD, 0, 2, offset))
                return
            indexed = self.match_indexed(expr[1])
            if indexed is not None:
                base, index, shift = indexed
                self.compile_expr(expr[2], 0)
                self.emit(enc_r(OP_PUSH, 0, 0))
                self.emit_atom(2, base)
                self.emit_atom(1, index)
                if shift:
                    self.emit(enc_i(OP_SHL, 1, shift))
                self.emit(enc_r(OP_POP, 0, 0))
                self.emit(enc_r3(OP_STX, 0, 2, 1))
                return
            self.compile_expr(expr[1], 0)
            self.emit(enc_r(OP_PUSH, 0, 0))
            self.compile_expr(expr[2], 0)
            self.emit(enc_r(OP_MOV, 1, 0))
            self.emit(enc_r(OP_POP, 0, 0))
            self.emit(enc_r(OP_ST_IND, 0, 1))
            return

        if op == "bit-not":
            self.compile_expr(expr[1], 0)
            self.emit(enc_r(OP_NOT, 0, 0))
            return

        if op in ("shl", "shr", "sar"):
            if (
                len(expr) != 3
                or not isinstance(expr[2], int)
                or isinstance(expr[2], bool)
            ):
                raise SyntaxError(f"{op}: сдвиг должен быть целым литералом")
            shift_ops = {"shl": OP_SHL, "shr": OP_SHR, "sar": OP_SAR}
            self.compile_expr(expr[1], 0)
            self.emit(enc_i(shift_ops[op], 0, expr[2]))
            return

        if op == "get-sp":
            self.emit(enc_i(OP_MFSR, 0, SR_SP))
            return

        if op == "set-sp":
            self.compile_expr(expr[1], 0)
            self.emit(enc_i(OP_MTSR, 0, SR_SP))
            return

        if op == "get-flags":
            self.emit(enc_i(OP_MFSR, 0, SR_FLAGS))
            return

        if op == "set-flags":
            self.compile_expr(expr[1], 0)
            self.emit(enc_i(OP_MTSR, 0, SR_FLAGS))
            return

        if op == "loop":
            if len(expr) < 3:
                raise SyntaxError("loop: нужен счётчик и тело")
            self.compile_expr(expr[1], 0)
            self.emit(enc_r(OP_MOV, 2, 0))
            self.emit(enc_i(OP_CMPI, 2, 0))
            jle_end = self.emit(enc_j(OP_JLE, 0))
            start = self.here()
            self.emit(enc_r(OP_PUSH, 2, 0))
            for stmt in expr[2:]:
                self.compile_expr(stmt, 0)
            self.emit(enc_r(OP_POP, 2, 0))
            self.emit(enc_m(OP_LOOP, 2, start))
            self.patch(jle_end, self.here())
            self.emit(enc_i(OP_LDI, 0, 0))
            return

        if op == "buf":
            n = expr[1]
            if not isinstance(n, int) or n < 0:
                raise SyntaxError("buf: размер должен быть неотрицательным целым")
            self.emit_addr(0, self.alloc(n))
            return

        if op == "poly":
            self.emit_poly(expr)
            return

        if op in self.funcs:
            self.emit_call(op, expr[1:])
            return

        bin_ops = {
            "+",
            "-",
            "*",
            "/",
            "%",
            "adc",
            "sbc",
            "bit-and",
            "bit-or",
            "bit-xor",
        }
        if op in bin_ops:
            if len(expr) < 3:
                raise SyntaxError(f"{op}: нужно минимум 2 аргумента")
            self.emit_binop(op, expr[1:], 0)
            return

        def cmp_setup() -> None:
            left, right = expr[1], expr[2]
            if self.is_atom(left) and self.is_atom(right):
                self.emit_atom(0, left)
                addr: int | None
                if isinstance(right, int) and not isinstance(right, bool):
                    if IMM_MIN <= right <= IMM_MAX:
                        self.emit(enc_i(OP_CMPI, 0, right))
                        return
                    addr = self.add_literal(right)
                else:
                    addr = self.atom_addr(right)
                    if addr is None:
                        raise SyntaxError(f"Некорректный операнд сравнения: {right!r}")
                self.emit(enc_m(OP_CMP_M, 0, addr))
                return
            self.compile_expr(left, 0)
            self.emit(enc_r(OP_PUSH, 0, 0))
            self.compile_expr(right, 0)
            self.emit(enc_r(OP_MOV, 1, 0))
            self.emit(enc_r(OP_POP, 0, 0))
            self.emit(enc_r(OP_CMP, 0, 1))

        def cmp_finish(jump_op: int, true_on_jump: bool) -> None:
            self.emit(enc_i(OP_LDI, 1, 1 if true_on_jump else 0))
            j = self.emit(enc_j(jump_op, 0))
            self.emit(enc_i(OP_LDI, 1, 0 if true_on_jump else 1))
            self.patch(j, self.here())
            self.emit(enc_r(OP_MOV, 0, 1))

        if op == "=":
            cmp_setup()
            cmp_finish(OP_JZ, True)
            return

        if op == "/=":
            cmp_setup()
            cmp_finish(OP_JNZ, True)
            return

        if op == "<":
            cmp_setup()
            cmp_finish(OP_JL, True)
            return

        if op == ">":
            cmp_setup()
            self.emit(enc_i(OP_LDI, 1, 0))
            jz = self.emit(enc_j(OP_JZ, 0))
            jl = self.emit(enc_j(OP_JL, 0))
            self.emit(enc_i(OP_LDI, 1, 1))
            self.patch(jz, self.here())
            self.patch(jl, self.here())
            self.emit(enc_r(OP_MOV, 0, 1))
            return

        if op == "<=":
            cmp_setup()
            self.emit(enc_i(OP_LDI, 1, 1))
            jl = self.emit(enc_j(OP_JL, 0))
            jz = self.emit(enc_j(OP_JZ, 0))
            self.emit(enc_i(OP_LDI, 1, 0))
            self.patch(jl, self.here())
            self.patch(jz, self.here())
            self.emit(enc_r(OP_MOV, 0, 1))
            return

        if op == ">=":
            cmp_setup()
            self.emit(enc_i(OP_LDI, 1, 0))
            jl = self.emit(enc_j(OP_JL, 0))
            self.emit(enc_i(OP_LDI, 1, 1))
            self.patch(jl, self.here())
            self.emit(enc_r(OP_MOV, 0, 1))
            return

        raise SyntaxError(f"Неизвестная форма: {op}")

    def emit_poly(self, expr: list[Any]) -> None:
        if len(expr) < 2:
            raise SyntaxError("poly: нужен хотя бы свободный член")
        c0 = expr[1]
        pairs = expr[2:]
        if not isinstance(c0, int):
            raise SyntaxError("poly: коэффициенты должны быть литералами")
        for p in pairs:
            if (
                not isinstance(p, list)
                or len(p) != 2
                or not isinstance(p[0], int)
                or not isinstance(p[1], int)
            ):
                raise SyntaxError("poly: ожидается (ci xi) из литералов")
        word = enc_i(OP_POLY, 0, len(pairs))
        self.emit(word)
        self.emit(c0 & 0xFFFFFFFF)
        for c, x in pairs:
            self.emit(c & 0xFFFFFFFF)
            self.emit(x & 0xFFFFFFFF)


def write_listing(code: list[int], path: str, data: list[int] | None = None) -> None:
    with open(path, "w", encoding="utf-8") as f:
        addr = 0
        while addr < len(code) * WORD_BYTES:
            instr = code[addr // WORD_BYTES]
            op = (instr >> 24) & 0xFF
            mnem = MNEMONICS.get(op, f"UNKNOWN_{op:02X}")
            f.write(f"0x{addr:04X} - 0x{instr:08X} - {mnem}\n")
            addr += WORD_BYTES
            if op == OP_POLY:
                n = instr & 0xFFFFF
                for _ in range(1 + 2 * n):
                    if addr >= len(code) * WORD_BYTES:
                        break
                    f.write(
                        f"0x{addr:04X} - 0x{code[addr // WORD_BYTES]:08X} - .word\n"
                    )
                    addr += WORD_BYTES

        if data:
            base = 0x0100
            for idx, value in enumerate(data):
                f.write(
                    f"0x{base + idx * WORD_BYTES:04X} - "
                    f"0x{value & 0xFFFFFFFF:08X} - .data\n"
                )


def write_ast(ast: list[Any], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for expr in ast:
            f.write(ast_to_string(expr) + "\n")


def load_program(path: str) -> list[Any]:
    with open(path, encoding="utf-8") as f:
        return parse_program(f.read())


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python translator.py <source.lisp> <target.bin>")
        sys.exit(1)

    ast = load_program(sys.argv[1])
    ast_path = sys.argv[2].replace(".bin", ".ast")
    write_ast(ast, ast_path)
    print(f"AST сохранён в {ast_path}")

    program = ast
    if os.path.exists(STDLIB_PATH):
        program = merge_programs(load_program(STDLIB_PATH), ast)

    gen = CodeGen()
    code, data, entry = gen.compile(program)

    binary = b""
    binary += struct.pack(">I", entry)
    binary += struct.pack(">I", len(data))
    for instr in code:
        binary += struct.pack(">I", instr)
    for d in data:
        binary += struct.pack(">I", d)
    with open(sys.argv[2], "wb") as f:
        f.write(binary)

    lst_path = sys.argv[2].replace(".bin", ".lst")
    write_listing(code, lst_path, data)
    print(f"Листинг сохранён в {lst_path}")

    print(f"OK: {len(code)} инструкций, {len(data)} слов данных.")


if __name__ == "__main__":
    main()
