import dis
import opcode

print(len(opcode.opmap) > 50, opcode.opname[opcode.opmap["COMPARE_OP"]], opcode.opmap["LOAD_CONST"] in opcode.hasconst, opcode.cmp_op, len(opcode.hasjump) > 3, dis.COMPILER_FLAG_NAMES[4])


