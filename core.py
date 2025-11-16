#!/usr/bin/env python3
import ast
import json
from typing import Dict, Optional, Tuple, List

# Tipi logici interni: 'int', 'float', 'bool', 'string', 'void'
CPP_TYPE_MAP = {
    "int": "int",
    "float": "double",
    "bool": "bool",
    "string": "std::string",
    "void": "void",
}


class TranspileError(Exception):
    pass


def annotation_to_type(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        if node.id == "None":
            return "void"
        if node.id in ("int", "float", "bool", "str"):
            return {
                "int": "int",
                "float": "float",
                "bool": "bool",
                "str": "string",
            }[node.id]

    if isinstance(node, ast.Constant) and node.value is None:
        return "void"

    raise TranspileError(f"Unsupported type annotation: {ast.unparse(node)}")


class Scope:
    def __init__(self, parent: Optional["Scope"] = None):
        self.parent = parent
        self.vars: Dict[str, str] = {}

    def define(self, name: str, typ: str):
        self.vars[name] = typ

    def set(self, name: str, typ: str):
        if name in self.vars:
            self.vars[name] = typ
        elif self.parent:
            self.parent.set(name, typ)
        else:
            self.vars[name] = typ

    def lookup(self, name: str) -> Optional[str]:
        if name in self.vars:
            return self.vars[name]
        if self.parent:
            return self.parent.lookup(name)
        return None


class Transpiler:
    def __init__(self, modules: List[ast.Module], module_names: List[str]):
        self.modules = modules
        self.module_names = module_names
        self.module_name_set = set(module_names)

        self.lines: List[str] = []
        self.indent_level = 0
        self.global_scope = Scope()
        self.functions: Dict[str, Tuple[str, List[str]]] = {}
        self.main_guard_body: Optional[List[ast.stmt]] = None

        # alias -> nome_reale_funzione
        self.function_aliases: Dict[str, str] = {}

    # ----------------------------
    # Utility di scrittura codice
    # ----------------------------
    def emit(self, line: str = ""):
        indent = "    " * self.indent_level
        self.lines.append(indent + line)

    def indent(self):
        self.indent_level += 1

    def dedent(self):
        self.indent_level = max(0, self.indent_level - 1)

    # ----------------------------
    # Inferenza espressioni
    # ----------------------------
    def infer_expr(self, node: ast.expr, scope: Scope) -> Tuple[str, str]:
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool):
                return ("true" if v else "false", "bool")
            elif isinstance(v, int):
                return (str(v), "int")
            elif isinstance(v, float):
                return (repr(v), "float")
            elif isinstance(v, str):
                return (json.dumps(v), "string")
            else:
                raise TranspileError(f"Unsupported constant: {v!r}")

        if isinstance(node, ast.Name):
            name = node.id
            # alias funzione → sostituisco
            if name in self.function_aliases:
                name = self.function_aliases[name]
            t = scope.lookup(name)
            if t is None:
                if name in self.functions:
                    raise TranspileError("Functions cannot be used as values")
                raise TranspileError(f"Use of undefined variable '{node.id}'")
            return (name, t)

        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            code, typ = self.infer_expr(node.operand, scope)
            if typ not in ("int", "float"):
                raise TranspileError("Unary - only supported for numbers")
            return ("(-" + code + ")", typ)

        if isinstance(node, ast.BinOp):
            left_code, left_type = self.infer_expr(node.left, scope)
            right_code, right_type = self.infer_expr(node.right, scope)

            if left_type == right_type == "string" and isinstance(node.op, ast.Add):
                return (f"({left_code} + {right_code})", "string")

            if left_type not in ("int", "float") or right_type not in ("int", "float"):
                raise TranspileError("Binary ops only supported for int/float or str+str")

            if "float" in (left_type, right_type):
                result_type = "float"
            else:
                result_type = "int"

            op = node.op
            if isinstance(op, ast.Add):
                op_str = "+"
            elif isinstance(op, ast.Sub):
                op_str = "-"
            elif isinstance(op, ast.Mult):
                op_str = "*"
            elif isinstance(op, ast.Div):
                op_str = "/"
            elif isinstance(op, ast.Mod):
                op_str = "%"
            else:
                raise TranspileError(f"Unsupported binary operator: {type(op)}")

            return (f"({left_code} {op_str} {right_code})", result_type)

        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                op_str = "&&"
            elif isinstance(node.op, ast.Or):
                op_str = "||"
            else:
                raise TranspileError("Unsupported boolean operator")

            parts = []
            for v in node.values:
                c, t = self.infer_expr(v, scope)
                if t != "bool":
                    raise TranspileError("Boolean ops only allowed on bool")
                parts.append(c)
            return ("(" + f" {op_str} ".join(parts) + ")", "bool")

        if isinstance(node, ast.Compare):
            if len(node.ops) != 1 or len(node.comparators) != 1:
                raise TranspileError("Only simple comparisons supported (a < b)")
            left_code, left_type = self.infer_expr(node.left, scope)
            right_code, right_type = self.infer_expr(node.comparators[0], scope)

            op = node.ops[0]
            if isinstance(op, ast.Eq):
                op_str = "=="
            elif isinstance(op, ast.NotEq):
                op_str = "!="
            elif isinstance(op, ast.Lt):
                op_str = "<"
            elif isinstance(op, ast.LtE):
                op_str = "<="
            elif isinstance(op, ast.Gt):
                op_str = ">"
            elif isinstance(op, ast.GtE):
                op_str = ">="
            else:
                raise TranspileError("Unsupported comparison operator")

            return (f"({left_code} {op_str} {right_code})", "bool")

        # ----- chiamate funzione ----
        if isinstance(node, ast.Call):
            # caso: func(...)
            if isinstance(node.func, ast.Name):
                fname = node.func.id

                # alias?
                real_name = self.function_aliases.get(fname, fname)

                if real_name == "print":
                    raise TranspileError("print() cannot be used as value expression")

                if real_name == "range":
                    raise TranspileError("range() only allowed in for loops")

                if real_name not in self.functions:
                    raise TranspileError(f"Call to unknown function '{fname}'")

                ret_type, param_types = self.functions[real_name]
                if len(param_types) != len(node.args):
                    raise TranspileError(
                        f"Function '{real_name}' expects {len(param_types)} args"
                    )

                codes = []
                for i, arg in enumerate(node.args):
                    c, t = self.infer_expr(arg, scope)
                    if t != param_types[i]:
                        raise TranspileError(
                            f"Wrong type for argument {i+1} of '{fname}': got {t}, expected {param_types[i]}"
                        )
                    codes.append(c)

                return (f"{real_name}(" + ", ".join(codes) + ")", ret_type)

            # caso: module.func(...)
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                mod = node.func.value.id
                func = node.func.attr

                real_name = self.function_aliases.get(func, func)

                if real_name not in self.functions:
                    raise TranspileError(f"Call to unknown function '{mod}.{func}'")

                ret_type, param_types = self.functions[real_name]
                if len(param_types) != len(node.args):
                    raise TranspileError(
                        f"Function '{real_name}' expects {len(param_types)} args"
                    )

                codes = []
                for i, arg in enumerate(node.args):
                    c, t = self.infer_expr(arg, scope)
                    if t != param_types[i]:
                        raise TranspileError(
                            f"Wrong type for argument {i+1} of '{mod}.{func}': got {t}, expected {param_types[i]}"
                        )
                    codes.append(c)

                return (f"{real_name}(" + ", ".join(codes) + ")", ret_type)

            raise TranspileError("Unsupported call expression")

        raise TranspileError(f"Unsupported expression: {ast.dump(node)}")

    # ----------------------------
    # Statement
    # ----------------------------
    def transpile_assign(self, node: ast.Assign, scope: Scope):
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            raise TranspileError("Only simple assignments x = expr are supported")
        name = node.targets[0].id

        value_code, value_type = self.infer_expr(node.value, scope)
        existing = scope.lookup(name)

        if existing is None:
            scope.define(name, value_type)
            cpp_t = CPP_TYPE_MAP[value_type]
            self.emit(f"{cpp_t} {name} = {value_code};")
        else:
            if existing != value_type:
                raise TranspileError(
                    f"Cannot assign {value_type} to variable '{name}' of type {existing}"
                )
            self.emit(f"{name} = {value_code};")

    def transpile_ann_assign(self, node: ast.AnnAssign, scope: Scope):
        if not isinstance(node.target, ast.Name):
            raise TranspileError("Only x: T = expr supported")
        name = node.target.id
        var_type = annotation_to_type(node.annotation)

        if node.value is None:
            scope.define(name, var_type)
            cpp_t = CPP_TYPE_MAP[var_type]
            self.emit(f"{cpp_t} {name};")
        else:
            c, t = self.infer_expr(node.value, scope)
            if t != var_type:
                raise TranspileError(
                    f"Annotated type {var_type} does not match assigned {t}"
                )
            scope.define(name, var_type)
            cpp_t = CPP_TYPE_MAP[var_type]
            self.emit(f"{cpp_t} {name} = {c};")

    def transpile_if(self, node: ast.If, scope: Scope):
        test_code, t = self.infer_expr(node.test, scope)
        if t != "bool":
            raise TranspileError("if condition must be bool")
        self.emit(f"if {test_code} " + "{")
        self.indent()
        for s in node.body:
            self.transpile_stmt(s, scope)
        self.dedent()
        self.emit("}")
        if node.orelse:
            self.emit("else {")
            self.indent()
            for s in node.orelse:
                self.transpile_stmt(s, scope)
            self.dedent()
            self.emit("}")

    def transpile_while(self, node: ast.While, scope: Scope):
        test_code, t = self.infer_expr(node.test, scope)
        if t != "bool":
            raise TranspileError("while condition must be bool")
        self.emit(f"while {test_code} " + "{")
        self.indent()
        for s in node.body:
            self.transpile_stmt(s, scope)
        self.dedent()
        self.emit("}")

    def transpile_for(self, node: ast.For, scope: Scope):
        if not isinstance(node.target, ast.Name):
            raise TranspileError("for target must be a name")
        var = node.target.id

        if not isinstance(node.iter, ast.Call) or not isinstance(node.iter.func, ast.Name):
            raise TranspileError("for must iterate over range")
        if node.iter.func.id != "range":
            raise TranspileError("for must iterate over range")

        args = node.iter.args

        if len(args) == 1:
            start = "0"
            stop_code, stop_t = self.infer_expr(args[0], scope)
            if stop_t != "int":
                raise TranspileError("range(stop) requires int")
            step = "1"
        elif len(args) == 2:
            start_code, st_t = self.infer_expr(args[0], scope)
            stop_code, sp_t = self.infer_expr(args[1], scope)
            if st_t != "int" or sp_t != "int":
                raise TranspileError("range(start,stop) requires int")
            start = start_code
            step = "1"
        elif len(args) == 3:
            start_code, st_t = self.infer_expr(args[0], scope)
            stop_code, sp_t = self.infer_expr(args[1], scope)
            step_code, ste_t = self.infer_expr(args[2], scope)
            if st_t != "int" or sp_t != "int" or ste_t != "int":
                raise TranspileError("range(start,stop,step) requires int")
            start = start_code
            step = step_code
        else:
            raise TranspileError("range supports 1-3 args")

        scope.define(var, "int")
        self.emit(
            f"for (int {var} = {start}; {var} < {stop_code}; {var} += {step}) " + "{"
        )
        self.indent()
        for s in node.body:
            self.transpile_stmt(s, scope)
        self.dedent()
        self.emit("}")

    def transpile_expr_stmt(self, node: ast.Expr, scope: Scope):
        value = node.value

        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            return

        if isinstance(value, ast.Call):
            if isinstance(value.func, ast.Name) and value.func.id == "print":
                pieces = []
                for i, arg in enumerate(value.args):
                    c, t = self.infer_expr(arg, scope)
                    if i > 0:
                        pieces.append('" "')
                    pieces.append(c)
                if not pieces:
                    self.emit("std::cout << std::endl;")
                else:
                    self.emit("std::cout << " + " << ".join(pieces) + " << std::endl;")
                return

            call_code, _ = self.infer_expr(value, scope)
            self.emit(f"{call_code};")
            return

        raise TranspileError("Unsupported expression statement")

    def transpile_return(self, node: ast.Return, scope: Scope, ret_type: str):
        if node.value is None:
            if ret_type != "void":
                raise TranspileError("Return without value in non-void function")
            self.emit("return;")
        else:
            c, t = self.infer_expr(node.value, scope)
            if t != ret_type:
                raise TranspileError(f"Return type {t} does not match {ret_type}")
            self.emit(f"return {c};")

    def transpile_stmt(self, node: ast.stmt, scope: Scope, func_return: Optional[str] = None):
        if isinstance(node, ast.Assign):
            self.transpile_assign(node, scope)
        elif isinstance(node, ast.AnnAssign):
            self.transpile_ann_assign(node, scope)
        elif isinstance(node, ast.If):
            self.transpile_if(node, scope)
        elif isinstance(node, ast.While):
            self.transpile_while(node, scope)
        elif isinstance(node, ast.For):
            self.transpile_for(node, scope)
        elif isinstance(node, ast.Expr):
            self.transpile_expr_stmt(node, scope)
        elif isinstance(node, ast.Return):
            if func_return is None:
                raise TranspileError("Return outside function")
            self.transpile_return(node, scope, func_return)
        elif isinstance(node, ast.Pass):
            return
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            # Già validati in validate_imports; qui ignoriamo come statement.
            return
        else:
            raise TranspileError(f"Unsupported statement: {ast.dump(node)}")

    # ----------------------------
    # Funzioni + import
    # ----------------------------
    def register_function_signatures(self):
        for mod in self.modules:
            for node in mod.body:
                if isinstance(node, ast.FunctionDef):
                    name = node.name
                    if name in self.functions:
                        raise TranspileError(f"Duplicate function '{name}'")
                    param_types = []
                    for arg in node.args.args:
                        if arg.annotation is None:
                            raise TranspileError(
                                f"Parameter '{arg.arg}' in function '{name}' needs a type"
                            )
                        t = annotation_to_type(arg.annotation)
                        param_types.append(t)
                    if node.returns is None:
                        raise TranspileError(
                            f"Function '{name}' needs a return type"
                        )
                    ret = annotation_to_type(node.returns)
                    self.functions[name] = (ret, param_types)

    def validate_imports(self):
        """
        Errore immediato se si importa un modulo non presente tra gli input.
        """
        for mod in self.modules:
            for node in mod.body:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        modname = alias.name.split(".")[0]
                        if modname not in self.module_name_set:
                            raise TranspileError(
                                f"Imported module '{modname}' not provided as input"
                            )
                elif isinstance(node, ast.ImportFrom):
                    if node.module is None:
                        raise TranspileError("Relative imports are not supported")
                    modname = node.module.split(".")[0]
                    if modname not in self.module_name_set:
                        raise TranspileError(
                            f"Imported module '{modname}' not provided as input"
                        )

    def register_import_aliases(self):
        """
        Gestisce:
            from utils import hello
            from utils import hello as h
        Mappando h -> hello (o hello -> hello) dentro self.function_aliases.
        Se la funzione non esiste, errore.
        """
        for mod in self.modules:
            for node in mod.body:
                if isinstance(node, ast.ImportFrom):
                    if node.module is None:
                        continue
                    for a in node.names:
                        orig = a.name
                        alias = a.asname or a.name
                        if orig not in self.functions:
                            raise TranspileError(
                                f"Function '{orig}' imported from '{node.module}' not found"
                            )
                        self.function_aliases[alias] = orig

    def is_main_guard(self, test: ast.expr) -> bool:
        if isinstance(test, ast.Compare):
            if isinstance(test.left, ast.Name) and test.left.id == "__name__":
                if len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
                    if len(test.comparators) == 1:
                        right = test.comparators[0]
                        if isinstance(right, ast.Constant) and right.value == "__main__":
                            return True
        return False

    def find_main_guard(self):
        for mod in self.modules:
            for node in mod.body:
                if isinstance(node, ast.If) and self.is_main_guard(node.test):
                    if self.main_guard_body is not None:
                        raise TranspileError("Multiple __main__ guards found")
                    self.main_guard_body = node.body

    def transpile_function(self, f: ast.FunctionDef):
        name = f.name
        ret, param_types = self.functions[name]
        cpp_ret = CPP_TYPE_MAP[ret]

        params = []
        scope = Scope(parent=self.global_scope)
        for arg, typ in zip(f.args.args, param_types):
            params.append(f"{CPP_TYPE_MAP[typ]} {arg.arg}")
            scope.define(arg.arg, typ)

        self.emit(f"{cpp_ret} {name}(" + ", ".join(params) + ") {")
        self.indent()
        for stmt in f.body:
            self.transpile_stmt(stmt, scope, func_return=ret)
        self.dedent()
        self.emit("}")
        self.emit("")

    # ----------------------------
    # Transpile completo
    # ----------------------------
    def transpile(self) -> str:
        self.emit("#include <iostream>")
        self.emit("#include <string>")
        self.emit("")

        # 1) controlla subito gli import
        self.validate_imports()
        # 2) registra tutte le funzioni
        self.register_function_signatures()
        # 3) registra alias dagli import-from
        self.register_import_aliases()
        # 4) trova il main guard
        self.find_main_guard()

        # Funzioni
        for mod in self.modules:
            for node in mod.body:
                if isinstance(node, ast.FunctionDef):
                    self.transpile_function(node)

        # main()
        if self.main_guard_body is not None:
            self.emit("int main() {")
            self.indent()
            scope = Scope(parent=self.global_scope)
            for stmt in self.main_guard_body:
                self.transpile_stmt(stmt, scope)
            self.emit("return 0;")
            self.dedent()
            self.emit("}")
        elif "main" in self.functions:
            self.emit("int main() {")
            self.indent()
            self.emit("main();")
            self.emit("return 0;")
            self.dedent()
            self.emit("}")
        else:
            self.emit("int main() { return 0; }")

        return "\n".join(self.lines)
