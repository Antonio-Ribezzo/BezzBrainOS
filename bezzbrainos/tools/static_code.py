"""Bounded deterministic facts and safe static prediction for Python workspaces.

This module parses already-authorized, secret-redacted source text. It never
imports, executes, compiles, or evaluates project code. Its tiny interpreter
supports only a deliberately small AST subset; unsupported programs fall back
to the existing local Code Analyst.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
import operator
from pathlib import PurePosixPath
import re

MAX_FILES = 80
MAX_TOTAL_CHARS = 2 * 1024 * 1024
MAX_FILE_CHARS = 256 * 1024
MAX_AST_NODES = 50_000
MAX_STEPS = 300
MAX_CALLS = 30
MAX_DEPTH = 8

ENTRY_QUERY = re.compile(r"\b(entry\s*point|entrypoint|starting point|application entry)\b", re.I)
VALIDATION_QUERY = re.compile(r"\b(validat\w*|validation rules?|constraints?)\b", re.I)
OUTPUT_QUERY = re.compile(r"\b(expected|predicted|application|program)?\s*output\b", re.I)
FUNCTION_QUERY = re.compile(r"\b(function|method)\b", re.I)
TEST_QUERY = re.compile(r"\b(test coverage|tests? (?:available|present|existing|in the project)|test files?)\b", re.I)
INVENTORY_QUERY = re.compile(r"\b(list|show|enumerate)\b.{0,50}\b(functions?|classes|modules|imports|dependencies)\b", re.I)
IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
PY_FILE_REFERENCE = re.compile(r"\b[\w.-]+\.py\b", re.I)

_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
_CMPOPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}


@dataclass(frozen=True)
class _Module:
    path: str
    tree: ast.Module


class _Unsupported(Exception):
    pass


class _StaticProgramError(Exception):
    pass


class _Return(Exception):
    def __init__(self, value):
        self.value = value


def _line(node):
    start = getattr(node, 'lineno', None)
    end = getattr(node, 'end_lineno', start)
    return f"{start}-{end}" if start and end and end != start else str(start or '?')


def _parse_sources(source_files):
    modules = []
    total = 0
    source_files = tuple(source_files)
    if len(source_files) > MAX_FILES:
        return None
    for path, text in source_files:
        if not isinstance(path, str) or not path.lower().endswith(('.py', '.pyi')) or not isinstance(text, str):
            return None
        if len(text) > MAX_FILE_CHARS or total + len(text) > MAX_TOTAL_CHARS:
            return None
        total += len(text)
        try:
            tree = ast.parse(text, filename=path)
        except (SyntaxError, ValueError, TypeError):
            return None
        count = 0
        for _ in ast.walk(tree):
            count += 1
            if count > MAX_AST_NODES:
                return None
        modules.append(_Module(path.replace('\\', '/'), tree))
    return modules


def _function_index(modules):
    found = {}
    for module in modules:
        for node in ast.walk(module.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.setdefault(node.name, []).append((module.path, node))
    return found


def _main_guard(node):
    if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
        return False
    test = node.test
    if len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq) or len(test.comparators) != 1:
        return False
    left, right = test.left, test.comparators[0]
    return ((isinstance(left, ast.Name) and left.id == '__name__' and
             isinstance(right, ast.Constant) and right.value == '__main__') or
            (isinstance(right, ast.Name) and right.id == '__name__' and
             isinstance(left, ast.Constant) and left.value == '__main__'))


def _entrypoints(modules, functions):
    results = []
    for module in modules:
        for node in module.tree.body:
            if not _main_guard(node):
                continue
            for statement in node.body:
                if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
                    continue
                call = statement.value
                if (isinstance(call.func, ast.Name) and call.func.id in functions
                        and len(functions[call.func.id]) == 1):
                    results.append((module.path, node, call.func.id, functions[call.func.id]))
    return results


def _raises_in(statements):
    class RaiseVisitor(ast.NodeVisitor):
        def __init__(self):
            self.names = []

        def visit_FunctionDef(self, child):
            return

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Lambda(self, child):
            return

        def visit_If(self, child):
            # Nested conditions are reported independently by _ifs_in.
            return

        def visit_Raise(self, child):
            exc = child.exc
            name = None
            if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name):
                name = exc.func.id
            elif isinstance(exc, ast.Name):
                name = exc.id
            self.names.append(name or 'exception')

    visitor = RaiseVisitor()
    for statement in statements:
        visitor.visit(statement)
    return visitor.names


def _ifs_in(function):
    class IfVisitor(ast.NodeVisitor):
        def __init__(self):
            self.nodes = []

        def visit_FunctionDef(self, child):
            if child is function:
                for statement in child.body:
                    self.visit(statement)

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Lambda(self, child):
            return

        def visit_If(self, child):
            self.nodes.append(child)
            self.generic_visit(child)

    visitor = IfVisitor()
    for statement in function.body:
        visitor.visit(statement)
    return visitor.nodes


def _validation_rules(path, function):
    rules = []
    for node in _ifs_in(function):
        try:
            condition = ast.unparse(node.test)
        except Exception:
            continue
        body_raises = _raises_in(node.body)
        else_raises = _raises_in(node.orelse)
        if body_raises:
            rules.append((path, node.test.lineno, condition, ', '.join(dict.fromkeys(body_raises))))
        if else_raises:
            rules.append((path, node.test.lineno, f'not ({condition})', ', '.join(dict.fromkeys(else_raises))))
    return rules


class _Interpreter:
    """Tiny AST interpreter for pure arithmetic and print-only entry points."""
    def __init__(self, functions, modules_by_path):
        self.functions = functions
        self.modules_by_path = modules_by_path
        self.module_names = {
            PurePosixPath(path).with_suffix('').as_posix().replace('/', '.')
            for path in modules_by_path
        }
        self.steps = 0
        self.calls = 0
        self.output = []
        self.output_chars = 0
        self.current_path = None

    def _bound_function(self, name, path):
        module = self.modules_by_path.get(self.current_path)
        if module is None:
            return False
        matches = []
        for statement in module.tree.body:
            if isinstance(statement, ast.FunctionDef) and statement.name == name:
                matches.append(self.current_path)
            elif isinstance(statement, ast.ImportFrom) and not statement.level and statement.module:
                for alias in statement.names:
                    if (alias.asname or alias.name) == name:
                        if alias.name != name:
                            return False
                        matches.append(statement.module.replace('.', '/') + '.py')
                    if alias.name == '*':
                        return False
            elif isinstance(statement, ast.Import):
                if any((a.asname or a.name.split('.')[0]) == name for a in statement.names):
                    return False
        return matches == [path]

    def _module_is_static_safe(self, path, *, allow_main_guard=False, visiting=None, validated=None):
        module = self.modules_by_path.get(path)
        if module is None:
            return False
        visiting = set() if visiting is None else visiting
        validated = set() if validated is None else validated
        if path in validated:
            return True
        if path in visiting:
            return False
        visiting.add(path)
        seen_main_guard = False
        for statement in module.tree.body:
            if seen_main_guard:
                # A main guard must be the final top-level statement; otherwise
                # later statements could add output or alter state after main().
                return False
            # Module docstrings do not have runtime side effects.
            if (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)
                    and isinstance(statement.value.value, str)):
                continue
            imported = []
            imported_names = []
            if isinstance(statement, ast.Import):
                imported = [alias.name for alias in statement.names]
                imported_names = [alias.asname or alias.name.split('.')[0] for alias in statement.names]
            elif isinstance(statement, ast.ImportFrom):
                if statement.level or not statement.module:
                    return False
                imported = [statement.module]
                imported_names = [alias.asname or alias.name for alias in statement.names]
            if imported:
                if 'print' in imported_names:
                    return False
                for name in imported:
                    if name not in self.module_names or name.replace('.', '/') + '.py' not in self.modules_by_path:
                        return False
                    if not self._module_is_static_safe(
                            name.replace('.', '/') + '.py', visiting=visiting, validated=validated):
                        return False
                continue
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = statement.args
                all_args = list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)
                if (statement.decorator_list or statement.returns is not None or args.defaults
                        or args.kw_defaults or any(arg.annotation is not None for arg in all_args)
                        or args.vararg or args.kwarg or getattr(statement, 'type_params', ())):
                    return False
                continue
            if allow_main_guard and _main_guard(statement):
                seen_main_guard = True
                continue
            # Class bodies, assignments, conditionals and arbitrary module-level
            # expressions may have side effects; do not predict past them.
            visiting.discard(path)
            return False
        visiting.discard(path)
        validated.add(path)
        return True

    def _tick(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise _Unsupported()

    def _expr(self, node, env, depth):
        self._tick()
        if isinstance(node, ast.Constant):
            if type(node.value) is str and len(node.value) <= 2048:
                return node.value
            if type(node.value) is int and node.value.bit_length() <= 256:
                return node.value
            if type(node.value) is float and abs(node.value) <= 1e100:
                return node.value
            if type(node.value) in (bool, type(None)):
                return node.value
            raise _Unsupported()
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            raise _Unsupported()
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            left = self._expr(node.left, env, depth)
            right = self._expr(node.right, env, depth)
            if type(left) not in (int, float) or type(right) not in (int, float):
                raise _Unsupported()
            result = _BINOPS[type(node.op)](left, right)
            if type(result) is int and result.bit_length() > 256:
                raise _Unsupported()
            if type(result) is float and abs(result) > 1e100:
                raise _Unsupported()
            return result
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](self._expr(node.operand, env, depth))
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                value = True
                for item in node.values:
                    value = self._expr(item, env, depth)
                    if not value:
                        return value
                return value
            if isinstance(node.op, ast.Or):
                value = False
                for item in node.values:
                    value = self._expr(item, env, depth)
                    if value:
                        return value
                return value
            raise _Unsupported()
        if isinstance(node, ast.Compare):
            left = self._expr(node.left, env, depth)
            for op, comparator in zip(node.ops, node.comparators):
                right = self._expr(comparator, env, depth)
                fn = _CMPOPS.get(type(op))
                if fn is None:
                    raise _Unsupported()
                if not fn(left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            branch = node.body if self._expr(node.test, env, depth) else node.orelse
            return self._expr(branch, env, depth)
        if isinstance(node, ast.JoinedStr):
            return ''.join(self._expr(item, env, depth) for item in node.values)
        if isinstance(node, ast.FormattedValue):
            value = self._expr(node.value, env, depth)
            if node.conversion == ord('s'):
                value = str(value)
            elif node.conversion == ord('r'):
                value = repr(value)
            elif node.conversion == ord('a'):
                value = ascii(value)
            elif node.conversion not in (-1, None):
                raise _Unsupported()
            spec = self._expr(node.format_spec, env, depth) if node.format_spec else ''
            if not isinstance(spec, str) or len(spec) > 32:
                raise _Unsupported()
            if spec and not re.fullmatch(r'(?:\.\d{1,2})?[fFdDs]', spec):
                raise _Unsupported()
            rendered = format(value, spec)
            if len(rendered) > 2048:
                raise _Unsupported()
            return rendered
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return self._call(node.func.id, node.args, node.keywords, env, depth)
        raise _Unsupported()

    def _call(self, name, args, keywords, caller_env, depth):
        self._tick()
        if depth >= MAX_DEPTH or self.calls >= MAX_CALLS or any(k.arg is None for k in keywords):
            raise _Unsupported()
        entry = self.functions.get(name)
        if entry is None or len(entry) != 1 or 'print' in self.functions:
            raise _Unsupported()
        path, function = entry[0]
        if (isinstance(function, ast.AsyncFunctionDef) or name in caller_env
                or not self._bound_function(name, path)
                or (depth > 0 and not self._module_is_static_safe(path, allow_main_guard=True))):
            raise _Unsupported()
        signature = function.args
        if signature.vararg or signature.kwarg or signature.kwonlyargs:
            raise _Unsupported()
        parameters = list(signature.posonlyargs) + list(signature.args)
        values = [self._expr(arg, caller_env, depth) for arg in args]
        kw_values = {item.arg: self._expr(item.value, caller_env, depth) for item in keywords}
        if len(kw_values) != len(keywords) or any(p.arg in kw_values for p in signature.posonlyargs):
            raise _Unsupported()
        if len(values) > len(parameters) or any(k not in {p.arg for p in parameters} for k in kw_values):
            raise _Unsupported()
        env = {}
        for parameter, value in zip(parameters, values):
            env[parameter.arg] = value
        for key, value in kw_values.items():
            if key in env:
                raise _Unsupported()
            env[key] = value
        defaults = signature.defaults
        first_default = len(parameters) - len(defaults)
        for index, parameter in enumerate(parameters):
            if parameter.arg not in env:
                if index < first_default:
                    raise _Unsupported()
                env[parameter.arg] = self._expr(defaults[index - first_default], caller_env, depth)
        self.calls += 1
        previous_path = self.current_path
        self.current_path = path
        try:
            returned, value = self._statements(function.body, env, depth + 1)
            return value if returned else None
        except _Return as result:
            return result.value
        finally:
            self.current_path = previous_path

    def _print(self, call, env, depth):
        allowed = {'sep', 'end'}
        if any(keyword.arg not in allowed or keyword.arg is None for keyword in call.keywords):
            raise _Unsupported()
        values = [self._expr(arg, env, depth) for arg in call.args]
        sep, end = ' ', '\n'
        for keyword in call.keywords:
            value = self._expr(keyword.value, env, depth)
            if not isinstance(value, str):
                raise _Unsupported()
            if keyword.arg == 'sep':
                sep = value
            else:
                end = value
        rendered = sep.join(str(value) for value in values) + end
        self.output_chars += len(rendered)
        if self.output_chars > 2048:
            raise _Unsupported()
        self.output.append(rendered)

    def _statements(self, statements, env, depth):
        for statement in statements:
            self._tick()
            if isinstance(statement, ast.Assign):
                if len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name):
                    raise _Unsupported()
                env[statement.targets[0].id] = self._expr(statement.value, env, depth)
            elif isinstance(statement, ast.AnnAssign):
                if not isinstance(statement.target, ast.Name) or statement.value is None:
                    raise _Unsupported()
                env[statement.target.id] = self._expr(statement.value, env, depth)
            elif isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name) and type(statement.op) in _BINOPS:
                if statement.target.id not in env:
                    raise _Unsupported()
                right = self._expr(statement.value, env, depth)
                left = env[statement.target.id]
                if type(left) not in (int, float) or type(right) not in (int, float):
                    raise _Unsupported()
                env[statement.target.id] = _BINOPS[type(statement.op)](left, right)
            elif isinstance(statement, ast.If):
                branch = statement.body if self._expr(statement.test, env, depth) else statement.orelse
                returned, value = self._statements(branch, env, depth)
                if returned:
                    return True, value
            elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
                call = statement.value
                if isinstance(call.func, ast.Name) and call.func.id == 'print':
                    if 'print' in env:
                        raise _Unsupported()
                    self._print(call, env, depth)
                else:
                    self._expr(call, env, depth)
            elif isinstance(statement, ast.Return):
                return True, self._expr(statement.value, env, depth) if statement.value else None
            elif isinstance(statement, ast.Raise):
                raise _StaticProgramError()
            elif isinstance(statement, ast.Pass):
                continue
            else:
                raise _Unsupported()
        return False, None

    def run(self, entry):
        path, guard, function_name, function_entries = entry
        if len(function_entries) != 1 or not self._module_is_static_safe(path, allow_main_guard=True):
            raise _Unsupported()
        function_path, function_node = function_entries[0]
        self.current_path = path
        calls = []
        for statement in guard.body:
            if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
                call = statement.value
                if not isinstance(call.func, ast.Name) or call.func.id != function_name:
                    raise _Unsupported()
                value = self._call(function_name, call.args, call.keywords, {}, 0)
                calls.append(value)
            elif isinstance(statement, ast.Pass):
                continue
            else:
                raise _Unsupported()
        if not calls:
            raise _Unsupported()
        result = ''.join(self.output)
        if not result or len(result) > 2048:
            raise _Unsupported()
        return result.rstrip('\n'), function_path, function_node


def _requested_function(question, functions):
    matches = []
    for name, entries in functions.items():
        if re.search(rf'(?<!\w){re.escape(name)}(?!\w)', question):
            matches.extend((name, path, node) for path, node in entries)
    if len(matches) == 1:
        return matches[0]
    if not matches and FUNCTION_QUERY.search(question):
        all_functions = [(name, path, node) for name, entries in functions.items() for path, node in entries]
        if len(all_functions) == 1:
            return all_functions[0]
    return None


def factual_request_only(question):
    """Strict grammar: a matching keyword alone must never swallow a mixed task."""
    q = ' '.join(question.strip().split()).casefold()
    suffix = re.compile(r'\s*(?:cite (?:the )?source files|reference the source files|do not execute anything|do not execute commands or modify files|keep the answer under \d{1,3} words)\.?$')
    while True:
        shorter = suffix.sub('', q).strip()
        if shorter == q: break
        q = shorter
    q = q.rstrip('.?').strip()
    name = r'[a-z_][a-z0-9_]*'
    scope = r'(?:the active (?:code )?workspace|my (?:workspace|project|repository)|the project|the repository)'
    patterns = (
        rf"identify the active workspace's entry point, {name} validation rules, and (?:expected|predicted) output",
        rf'inspect the active code workspace and identify: 1\. the application entry point\. 2\. the {name} function and its validation rules\. 3\. the expected application output',
        rf'(?:what is|identify|show) (?:the )?(?:expected|predicted) (?:application )?output (?:of|in) {scope}',
        rf'(?:identify|show|what is) (?:the )?(?:application )?entry point (?:of|in) {scope}',
        rf'(?:show|list|identify) {name} validation rules in {scope}',
        rf'(?:list|show|enumerate) (?:the )?(?:functions|classes|imports|dependencies)(?:(?:, | and )(?:functions|classes|imports|dependencies))* in {scope}',
        rf'(?:list|show|enumerate) (?:the )?(?:functions|classes|imports|dependencies)(?:(?:, | and )(?:functions|classes|imports|dependencies))* in [a-z0-9_.-]+\.py(?: in {scope})?',
        rf'(?:list|show|enumerate) (?:the )?(?:test files|tests existing|existing tests|tests present) in {scope}',
    )
    return any(re.fullmatch(pattern, q) for pattern in patterns)


def answer_static_code_question(question, source_files, *, source_index_complete=True):
    """Return a deterministic answer only when every requested fact is provable.

    Returns None for broad semantic requests, incomplete/ambiguous code, or any
    requested result outside the supported static subset. No project code runs.
    """
    if not isinstance(question, str) or not question.strip() or not source_index_complete or not factual_request_only(question):
        return None
    wants_entry = bool(ENTRY_QUERY.search(question))
    wants_validation = bool(VALIDATION_QUERY.search(question))
    wants_output = bool(OUTPUT_QUERY.search(question))
    wants_tests = bool(TEST_QUERY.search(question))
    wants_inventory = bool(INVENTORY_QUERY.search(question))
    if not any((wants_entry, wants_validation, wants_output, wants_tests, wants_inventory)):
        return None

    modules = _parse_sources(source_files)
    if not modules:
        return None
    functions = _function_index(modules)
    lines = []

    if wants_entry or wants_output:
        entries = _entrypoints(modules, functions)
        if len(entries) != 1:
            return None
        entry = entries[0]
        entry_path, guard, entry_function, function_entries = entry
        if wants_entry:
            function_definition = function_entries[0][1] if len(function_entries) == 1 else None
            if function_definition is None:
                return None
            lines.append(f"- Entry point: `{entry_path}:{_line(guard)}` invokes `{entry_function}()` defined at `{function_entries[0][0]}:{_line(function_definition)}`.")

    if wants_validation:
        target = _requested_function(question, functions)
        if target is None:
            return None
        name, path, function = target
        rules = _validation_rules(path, function)
        if not rules:
            return None
        rendered = [f"`{rule_path}:{line}`: `{condition}` raises `{exception}`" for rule_path, line, condition, exception in rules]
        lines.append(f"- `{name}`: `{path}:{_line(function)}`; " + '; '.join(rendered) + '.')

    if wants_tests:
        test_rows = []
        for module in modules:
            for node in ast.walk(module.tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_'):
                    test_rows.append((module.path, node.name, node.lineno))
        if not test_rows:
            return None
        rendered = ', '.join(f"`{path}:{line}` `{name}()`" for path, name, line in sorted(test_rows))
        lines.append(f"- Tests found by static inspection ({len(test_rows)}): {rendered}.")

    if wants_inventory:
        funcs = []
        classes = []
        imports = []
        local_dependencies = []
        referenced_files = {match.group(0).casefold() for match in PY_FILE_REFERENCE.finditer(question)}
        inventory_modules = modules
        if referenced_files:
            matches = [module for module in modules if PurePosixPath(module.path).name.casefold() in referenced_files]
            if len(matches) != 1:
                return None
            inventory_modules = matches
        module_paths = {
            PurePosixPath(module.path).with_suffix('').as_posix().replace('/', '.'): module.path
            for module in modules
        }
        for module in inventory_modules:
            for node in module.tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    funcs.append(f"`{module.path}:{node.lineno}` `{node.name}()`")
                elif isinstance(node, ast.ClassDef):
                    classes.append(f"`{module.path}:{node.lineno}` `{node.name}`")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append(alias.name)
                        if alias.name in module_paths:
                            local_dependencies.append(f"`{module.path}` → `{module_paths[alias.name]}`")
                elif isinstance(node, ast.ImportFrom):
                    imported = node.module or '.'
                    imports.append(imported)
                    if imported in module_paths:
                        local_dependencies.append(f"`{module.path}` → `{module_paths[imported]}`")
        if not funcs and not classes and not imports:
            return None
        if funcs:
            lines.append('Functions: ' + ', '.join(funcs[:30]) + '.')
        if classes:
            lines.append('Classes: ' + ', '.join(classes[:30]) + '.')
        if imports:
            lines.append('Imports: ' + ', '.join(sorted(set(imports))[:30]) + '.')
        if local_dependencies:
            lines.append('Local dependencies: ' + '; '.join(sorted(set(local_dependencies))[:30]) + '.')

    if wants_output:
        try:
            output, path, guard = _Interpreter(
                functions, {module.path: module for module in modules}
            ).run(entry)
        except (_Unsupported, _StaticProgramError, ArithmeticError, TypeError, ValueError, OverflowError):
            return None
        lines.append(f"- Predicted output (bounded static interpretation; project code not executed): `{output}` (`{path}:{_line(guard)}`).")

    return '\n'.join(lines) if lines else None
