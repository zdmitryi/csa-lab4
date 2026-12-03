import struct
import sys
from typing import Protocol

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
    PORT_IN_STATUS,
    PORT_OUT,
    PORT_OUT_DEBUG,
    SR_FLAGS,
    SR_SP,
    WORD_BYTES,
)

DMEM_SIZE = 0x100000
DMEM_WORDS = DMEM_SIZE // WORD_BYTES
STACK_TOP = DMEM_SIZE
DATA_START = 0x0100


def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def trunc_div(a: int, b: int) -> int:
    if b == 0:
        return 0
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def trunc_mod(a: int, b: int) -> int:
    if b == 0:
        return 0
    return a - trunc_div(a, b) * b


def mem_alu_compute(op: int, va: int, vb: int) -> tuple[int, bool, bool, bool]:
    if op == OP_ADD_M:
        u = va + vb
        return u & 0xFFFFFFFF, True, True, u > 0xFFFFFFFF
    if op == OP_SUB_M:
        u = va - vb
        return u & 0xFFFFFFFF, True, True, va < vb
    if op == OP_MUL_M:
        r = s32(va) * s32(vb)
        return r & 0xFFFFFFFF, True, True, False
    if op == OP_CMP_M:
        return (va - vb) & 0xFFFFFFFF, False, True, va < vb
    if op == OP_AND_M:
        return va & vb, True, False, False
    if op == OP_OR_M:
        return va | vb, True, False, False
    if op == OP_XOR_M:
        return va ^ vb, True, False, False
    raise ProcessorError(f"неизвестная mem-ALU операция 0x{op:02X}")


def pack_flags(flags: dict[str, int]) -> int:
    return flags["Z"] | (flags["N"] << 1) | (flags["C"] << 2)


def unpack_flags(value: int) -> dict[str, int]:
    return {"Z": value & 1, "N": (value >> 1) & 1, "C": (value >> 2) & 1}


class ProcessorError(Exception):
    pass


class ProcessorModel(Protocol):
    schedule: list[tuple[int, int]]
    ticks: int
    intr_count: int
    input_overrun: int
    error: str | None
    log: list[str]
    dmem: list[int]
    debug_output: str

    def run(self, limit: int = 10_000_000) -> str: ...


def load_binary(filename: str) -> tuple[int, list[int], list[int]]:
    with open(filename, "rb") as f:
        data = f.read()
    if len(data) < 8:
        raise ProcessorError(f"{filename}: файл слишком короткий")
    entry = struct.unpack(">I", data[0:4])[0]
    data_size = struct.unpack(">I", data[4:8])[0]
    offset = 8
    imem: list[int] = []
    code_end = len(data) - data_size * 4
    while offset < code_end:
        imem.append(struct.unpack(">I", data[offset : offset + 4])[0])
        offset += 4
    dmem: list[int] = [0] * DMEM_WORDS
    d_ptr = DATA_START // WORD_BYTES
    while offset < len(data):
        if d_ptr >= DMEM_WORDS:
            raise ProcessorError("данные не помещаются в DMEM")
        dmem[d_ptr] = struct.unpack(">I", data[offset : offset + 4])[0]
        offset += 4
        d_ptr += 1
    return entry, imem, dmem


def parse_schedule(text: str) -> list[tuple[int, int]]:
    events: list[tuple[int, int]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        tick_s, value_s = line.split(None, 1)
        tick = int(tick_s)
        value_s = value_s.strip()
        if value_s == "EOF":
            value = -1
        elif value_s == "\\n":
            value = 10
        elif value_s == "\\t":
            value = 9
        elif value_s == "\\s":
            value = 32
        elif len(value_s) == 1:
            value = ord(value_s)
        else:
            value = int(value_s)
        events.append((tick, value))
    events.sort(key=lambda e: e[0])
    return events


class Processor:
    def __init__(self, entry: int, imem: list[int], dmem: list[int]) -> None:
        self.pc: int = entry
        self.imem: list[int] = imem
        self.dmem: list[int] = dmem
        self.regs: list[int] = [0] * 4
        self.sp: int = STACK_TOP
        self.flags: dict[str, int] = {"Z": 0, "N": 0, "C": 0}
        self.output: str = ""
        self.halted: bool = False
        self.error: str | None = None
        self.ticks: int = 0
        self.state: str = "FETCH1"
        self.ir: int = 0
        self.log: list[str] = []

        self.intr_enabled: bool = False
        self.intr_pending: bool = False
        self.ctx_stack: list[tuple[int, dict[str, int], bool]] = []
        self.port_in: int | None = None
        self.port_valid: bool = False
        self.debug_output: str = ""
        self.wait_left: int = 0
        self.wait_kind: str = ""
        self.input_overrun: int = 0
        self.schedule: list[tuple[int, int]] = []
        self.schedule_pos: int = 0
        self.intr_count: int = 0

    @property
    def in_progress(self) -> bool:
        return bool(self.ctx_stack)

    def mem_read(self, addr: int) -> int:
        addr &= 0xFFFFFFFF
        if addr % WORD_BYTES:
            raise ProcessorError(
                f"невыровненное чтение DMEM: 0x{addr:X} (PC=0x{self.pc:04X})"
            )
        if not (0 <= addr < DMEM_SIZE):
            raise ProcessorError(
                f"чтение DMEM вне диапазона: 0x{addr:X} (PC=0x{self.pc:04X})"
            )
        return self.dmem[addr // WORD_BYTES]

    def mem_write(self, addr: int, value: int) -> None:
        addr &= 0xFFFFFFFF
        if addr % WORD_BYTES:
            raise ProcessorError(
                f"невыровненная запись в DMEM: 0x{addr:X} (PC=0x{self.pc:04X})"
            )
        if not (0 <= addr < DMEM_SIZE):
            raise ProcessorError(
                f"запись в DMEM вне диапазона: 0x{addr:X} (PC=0x{self.pc:04X})"
            )
        self.dmem[addr // WORD_BYTES] = value & 0xFFFFFFFF

    def push(self, value: int) -> None:
        if self.sp < WORD_BYTES:
            raise ProcessorError("переполнение стека")
        self.sp -= WORD_BYTES
        self.mem_write(self.sp, value)

    def pop(self) -> int:
        if self.sp >= STACK_TOP:
            raise ProcessorError(f"POP при пустом стеке (PC=0x{self.pc:04X})")
        value = self.mem_read(self.sp)
        self.sp += WORD_BYTES
        return value

    def deliver_input(self, value: int) -> None:
        if self.port_valid:
            self.input_overrun += 1
            return
        self.port_in = value
        self.port_valid = True
        self.intr_pending = True

    def port_read(self, port: int) -> int:
        if port == PORT_IN:
            if self.port_valid and self.port_in is not None:
                value = self.port_in
                self.port_valid = False
                return value
            return -1
        if port == PORT_IN_STATUS:
            return 1 if self.port_valid else 0
        return -1

    def port_write(self, port: int, value: int) -> None:
        ch = chr(value & 0xFF)
        if port == PORT_OUT:
            self.output += ch
        elif port == PORT_OUT_DEBUG:
            self.debug_output += ch
        else:
            raise ProcessorError(
                f"запись в несуществующий порт {port} (PC=0x{self.pc:04X})"
            )

    def check_schedule(self) -> None:
        while (
            self.schedule_pos < len(self.schedule)
            and self.schedule[self.schedule_pos][0] <= self.ticks
        ):
            _, value = self.schedule[self.schedule_pos]
            self.schedule_pos += 1
            self.deliver_input(value)

    def accept_interrupt(self) -> None:
        if not (self.intr_pending and self.intr_enabled):
            return
        vector = self.imem[0] if self.imem else 0
        self.intr_pending = False
        if vector == 0:
            return
        self.ctx_stack.append((self.pc, dict(self.flags), self.intr_enabled))
        self.intr_enabled = False
        self.pc = vector
        self.intr_count += 1
        self.log.append(
            f"tick={self.ticks:4d} | INTR accepted -> PC=0x{vector:04X} "
            f"depth={len(self.ctx_stack)}"
        )

    def set_flags(self, result: int, carry: bool) -> None:
        self.flags["Z"] = 1 if (result & 0xFFFFFFFF) == 0 else 0
        self.flags["N"] = 1 if (result & 0x80000000) else 0
        self.flags["C"] = 1 if carry else 0

    def dump_state(self, state: str | None = None) -> None:
        regs_str = " ".join(f"R{i}={self.regs[i]}" for i in range(4))
        flags_str = f"Z={self.flags['Z']} N={self.flags['N']} C={self.flags['C']}"
        intr_str = (
            f"INTR={'on' if self.in_progress else 'off'}"
            f" pend={1 if self.intr_pending else 0}"
        )
        name = self.state if state is None else state
        line = (
            f"tick={self.ticks:4d} | state={name:9s} | "
            f"PC=0x{self.pc:04X} | IR=0x{self.ir:08X} | {regs_str} | "
            f"{flags_str} | {intr_str}"
        )
        self.log.append(line)

    def step(self) -> bool:
        if self.halted:
            return False

        state = self.state

        if state in {"WAIT_MEM", "WAIT_EXEC"}:
            self.wait_left -= 1
            self.ticks += 1
            self.dump_state(state)
            if self.wait_left <= 0:
                self.state = "WB"
            return True

        if state == "FETCH1":
            self.check_schedule()
            self.accept_interrupt()
            self.state = "FETCH2"

        elif state == "FETCH2":
            if self.pc % WORD_BYTES:
                raise ProcessorError(f"невыровненный PC=0x{self.pc:04X}")
            if self.pc < 0 or self.pc + WORD_BYTES > len(self.imem) * WORD_BYTES:
                self.halted = True
                return False
            self.ir = self.imem[self.pc // WORD_BYTES]
            self.state = "DECODE"

        elif state == "DECODE":
            self.state = "EXEC"

        elif state == "EXEC":
            instr = self.ir
            op = (instr >> 24) & 0xFF
            rd = (instr >> 20) & 0xF
            rs = (instr >> 16) & 0xF
            imm = instr & 0xFFFFF
            if imm & (1 << 19):
                imm = imm | 0xFFF00000
            addr = instr & 0xFFFFF
            jaddr = instr & 0xFFFFFF
            rt = (instr >> 12) & 0xF
            disp = instr & 0xFFFF
            if disp & 0x8000:
                disp -= 0x10000

            if rd > 3:
                raise ProcessorError(
                    f"недопустимый номер регистра rd={rd} (PC=0x{self.pc:04X})"
                )
            if op in (OP_LDX, OP_STX, OP_ADDX, OP_CMPX) and rt > 3:
                raise ProcessorError(
                    f"недопустимый номер регистра rt={rt} (PC=0x{self.pc:04X})"
                )

            pc_updated = False

            if op == OP_HALT:
                self.halted = True
                self.state = "EXEC"
                return False
            if op == OP_NOP:
                pass

            elif op == OP_LDI:
                self.regs[rd] = imm

            elif op == OP_LD:
                self.regs[rd] = self.mem_read(addr)

            elif op == OP_LD_IND:
                self.regs[rd] = self.mem_read(self.regs[rs])

            elif op == OP_ST:
                self.mem_write(addr, self.regs[rd])

            elif op == OP_ST_IND:
                self.mem_write(self.regs[rd], self.regs[rs])

            elif op == OP_LDX:
                self.regs[rd] = self.mem_read(self.regs[rs] + self.regs[rt])

            elif op == OP_LDXD:
                self.regs[rd] = self.mem_read(self.regs[rs] + disp)

            elif op == OP_STX:
                self.mem_write(self.regs[rs] + self.regs[rt], self.regs[rd])

            elif op == OP_STXD:
                self.mem_write(self.regs[rs] + disp, self.regs[rd])

            elif op in (OP_ADDX, OP_ADDXD):
                base = self.regs[rs] + (self.regs[rt] if op == OP_ADDX else disp)
                value, write, sets, carry = mem_alu_compute(
                    OP_ADD_M, self.regs[rd], self.mem_read(base)
                )
                if sets:
                    self.set_flags(value, carry)
                if write:
                    self.regs[rd] = value

            elif op == OP_CMPX:
                base = self.regs[rs] + self.regs[rt]
                value, _, sets, carry = mem_alu_compute(
                    OP_CMP_M, self.regs[rd], self.mem_read(base)
                )
                if sets:
                    self.set_flags(value, carry)

            elif op in (
                OP_ADD_M,
                OP_SUB_M,
                OP_MUL_M,
                OP_CMP_M,
                OP_AND_M,
                OP_OR_M,
                OP_XOR_M,
            ):
                value, write, sets, carry = mem_alu_compute(
                    op, self.regs[rd], self.mem_read(addr)
                )
                if sets:
                    self.set_flags(value, carry)
                if write:
                    self.regs[rd] = value

            elif op in (OP_ADD_MM, OP_SUB_MM):
                dst = self.regs[rd]
                src = self.regs[rs]
                left = self.mem_read(dst)
                right = self.mem_read(src)
                compute = OP_ADD_M if op == OP_ADD_MM else OP_SUB_M
                value, _, sets, carry = mem_alu_compute(compute, left, right)
                if sets:
                    self.set_flags(value, carry)
                self.mem_write(dst, value)
                self.wait_left += 2
                self.wait_kind = "MEM"

            elif op == OP_SHL:
                self.regs[rd] = (self.regs[rd] << (imm & 31)) & 0xFFFFFFFF
                self.set_flags(self.regs[rd], False)

            elif op == OP_SHR:
                self.regs[rd] = (self.regs[rd] & 0xFFFFFFFF) >> (imm & 31)
                self.set_flags(self.regs[rd], False)

            elif op == OP_SAR:
                self.regs[rd] = (s32(self.regs[rd]) >> (imm & 31)) & 0xFFFFFFFF
                self.set_flags(self.regs[rd], False)

            elif op == OP_LOOP:
                self.set_flags(self.regs[rd] - 1, self.regs[rd] < 1)
                self.regs[rd] = (self.regs[rd] - 1) & 0xFFFFFFFF
                if self.regs[rd] != 0:
                    self.pc = addr
                    pc_updated = True

            elif op == OP_PUSHALL:
                for r in range(4):
                    self.push(self.regs[r])
                self.wait_left += 3
                self.wait_kind = "MEM"

            elif op == OP_POPALL:
                for r in reversed(range(4)):
                    self.regs[r] = self.pop()
                self.wait_left += 3
                self.wait_kind = "MEM"

            elif op == OP_MFSR:
                if imm == SR_SP:
                    self.regs[rd] = self.sp
                elif imm == SR_FLAGS:
                    self.regs[rd] = pack_flags(self.flags)
                else:
                    raise ProcessorError(
                        f"MFSR: неизвестный спецрегистр {imm} (PC=0x{self.pc:04X})"
                    )

            elif op == OP_MTSR:
                if imm == SR_SP:
                    self.sp = self.regs[rd]
                elif imm == SR_FLAGS:
                    self.flags = unpack_flags(self.regs[rd])
                else:
                    raise ProcessorError(
                        f"MTSR: неизвестный спецрегистр {imm} (PC=0x{self.pc:04X})"
                    )

            elif op == OP_ADD:
                u = self.regs[rd] + self.regs[rs]
                self.set_flags(u, u > 0xFFFFFFFF)
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_ADDI:
                u = self.regs[rd] + (imm & 0xFFFFFFFF)
                self.set_flags(u, u > 0xFFFFFFFF)
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_SUB:
                u = self.regs[rd] - self.regs[rs]
                self.set_flags(u, self.regs[rd] < self.regs[rs])
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_SUBI:
                u = self.regs[rd] - (imm & 0xFFFFFFFF)
                self.set_flags(u, self.regs[rd] < (imm & 0xFFFFFFFF))
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_MUL:
                r = s32(self.regs[rd]) * s32(self.regs[rs])
                self.set_flags(r, False)
                self.regs[rd] = r & 0xFFFFFFFF

            elif op == OP_DIV:
                self.regs[rd] = (
                    trunc_div(s32(self.regs[rd]), s32(self.regs[rs])) & 0xFFFFFFFF
                )

            elif op == OP_MOD:
                self.regs[rd] = (
                    trunc_mod(s32(self.regs[rd]), s32(self.regs[rs])) & 0xFFFFFFFF
                )

            elif op == OP_ADC:
                u = self.regs[rd] + self.regs[rs] + self.flags["C"]
                self.set_flags(u, u > 0xFFFFFFFF)
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_SBC:
                sub = self.regs[rs] + self.flags["C"]
                u = self.regs[rd] - sub
                self.set_flags(u, self.regs[rd] < sub)
                self.regs[rd] = u & 0xFFFFFFFF

            elif op == OP_CMP:
                u = self.regs[rd] - self.regs[rs]
                self.set_flags(u, self.regs[rd] < self.regs[rs])

            elif op == OP_CMPI:
                u = self.regs[rd] - (imm & 0xFFFFFFFF)
                self.set_flags(u, self.regs[rd] < (imm & 0xFFFFFFFF))

            elif op == OP_AND:
                self.regs[rd] = (self.regs[rd] & self.regs[rs]) & 0xFFFFFFFF

            elif op == OP_OR:
                self.regs[rd] = (self.regs[rd] | self.regs[rs]) & 0xFFFFFFFF

            elif op == OP_XOR:
                self.regs[rd] = (self.regs[rd] ^ self.regs[rs]) & 0xFFFFFFFF

            elif op == OP_NOT:
                self.regs[rd] = (~self.regs[rd]) & 0xFFFFFFFF

            elif op == OP_PUSH:
                self.push(self.regs[rd])

            elif op == OP_POP:
                self.regs[rd] = self.pop()

            elif op == OP_MOV:
                self.regs[rd] = self.regs[rs]

            elif op == OP_JMP:
                self.pc = jaddr
                pc_updated = True

            elif op == OP_JZ:
                if self.flags["Z"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_JNZ:
                if not self.flags["Z"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_JL:
                if self.flags["N"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_JG:
                if not self.flags["N"] and not self.flags["Z"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_JLE:
                if self.flags["N"] or self.flags["Z"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_JGE:
                if not self.flags["N"]:
                    self.pc = jaddr
                    pc_updated = True

            elif op == OP_CALL:
                self.push(self.pc + WORD_BYTES)
                self.pc = jaddr
                pc_updated = True

            elif op == OP_RET:
                self.pc = self.pop()
                pc_updated = True

            elif op == OP_OUT:
                self.port_write(imm, self.regs[rd])

            elif op == OP_IN:
                self.regs[rd] = self.port_read(imm)

            elif op == OP_EI:
                self.intr_enabled = True

            elif op == OP_DI:
                self.intr_enabled = False

            elif op == OP_IRET:
                if not self.ctx_stack:
                    raise ProcessorError("IRET при пустом стеке контекстов")
                self.pc, self.flags, self.intr_enabled = self.ctx_stack.pop()
                pc_updated = True

            elif op == OP_POLY:
                n = instr & 0xFFFFF
                base = self.pc // WORD_BYTES
                operands = []
                for k in range(1 + 2 * n):
                    if base + 1 + k >= len(self.imem):
                        raise ProcessorError("POLY: операнды за границей IMEM")
                    operands.append(self.imem[base + 1 + k])
                result = s32(operands[0])
                for k in range(n):
                    result += s32(operands[1 + 2 * k]) * s32(operands[2 + 2 * k])
                self.regs[rd] = result & 0xFFFFFFFF
                self.pc += WORD_BYTES * (2 + 2 * n)
                pc_updated = True
                self.wait_left += 1 + 4 * n
                self.wait_kind = "EXEC"

            else:
                raise ProcessorError(
                    f"неизвестный опкод 0x{op:02X} (PC=0x{self.pc:04X})"
                )

            if not pc_updated:
                self.pc += WORD_BYTES
            if self.wait_left > 0:
                self.state = "WAIT_" + self.wait_kind
            else:
                self.state = "WB"

        elif state == "WB":
            self.state = "FETCH1"

        self.ticks += 1
        self.dump_state(state)
        return True

    def run(self, limit: int = 10000000) -> str:
        try:
            while not self.halted and self.ticks < limit:
                if not self.step():
                    break
        except ProcessorError as e:
            self.error = str(e)
            self.halted = True
        return self.output


def main() -> None:
    if len(sys.argv) < 2:
        print(
            "Usage: python machine.py <binary> [input_file] "
            "[--schedule <file>] [--log <file>] [--limit N] "
            "[--pipeline | --no-pipeline]"
        )
        sys.exit(1)

    binary_path = sys.argv[1]
    input_path = None
    log_path = None
    schedule_path = None
    dmem_path = None
    limit = 10000000
    model = "pipeline"

    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--log" and i + 1 < len(args):
            log_path = args[i + 1]
            i += 2
        elif args[i] == "--dump-dmem" and i + 1 < len(args):
            dmem_path = args[i + 1]
            i += 2
        elif args[i] == "--schedule" and i + 1 < len(args):
            schedule_path = args[i + 1]
            i += 2
        elif args[i] == "--limit" and i + 1 < len(args):
            limit = int(args[i + 1])
            i += 2
        elif args[i] == "--pipeline":
            model = "pipeline"
            i += 1
        elif args[i] == "--no-pipeline":
            model = "multicycle"
            i += 1
        else:
            input_path = args[i]
            i += 1

    try:
        entry, imem, dmem = load_binary(binary_path)
    except (OSError, ProcessorError) as e:
        print(f"Ошибка загрузки: {e}", file=sys.stderr)
        sys.exit(2)

    if model == "pipeline":
        from pipeline import PipelineProcessor

        proc: ProcessorModel = PipelineProcessor(entry, imem, dmem)
    else:
        proc = Processor(entry, imem, dmem)

    if schedule_path:
        with open(schedule_path, encoding="utf-8") as f:
            proc.schedule = parse_schedule(f.read())
    elif input_path:
        try:
            with open(input_path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            print(f"Входной файл не найден: {input_path}", file=sys.stderr)
            text = ""
        events = [(10 + 1000 * k, ord(ch)) for k, ch in enumerate(text)]
        events.append((10 + 1000 * len(text), -1))
        proc.schedule = events

    out = proc.run(limit)

    if log_path:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(proc.log))
        print(f"Лог сохранён в {log_path}", file=sys.stderr)

    if dmem_path:
        with open(dmem_path, "w", encoding="utf-8") as f:
            for idx, value in enumerate(proc.dmem):
                if value:
                    f.write(f"0x{idx * WORD_BYTES:05X} - 0x{value & 0xFFFFFFFF:08X}\n")
        print(f"Дамп DMEM сохранён в {dmem_path}", file=sys.stderr)

    print(out, end="")
    print(f"\n\nИтого тактов: {proc.ticks}", file=sys.stderr)
    print(
        f"Прерываний: {proc.intr_count}, переполнений входа: {proc.input_overrun}",
        file=sys.stderr,
    )
    print(f"Модель: {model} ", file=sys.stderr)
    if proc.debug_output:
        print(f"Отладочный порт: {proc.debug_output!r}", file=sys.stderr)

    if proc.error:
        print(f"ОШИБКА МОДЕЛИ: {proc.error}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
