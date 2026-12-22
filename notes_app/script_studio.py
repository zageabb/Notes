"""Bounded Python-syntax document transformations.

This is an interpreter for a closed subset of Python AST, not a Python sandbox.
Never compile/exec/eval user code or dispatch arbitrary Python attributes.
All values are inert primitives; only proposed operations leave the interpreter.
"""
import ast
import hashlib

from . import ai_operations as plans
from .models import db

MAX_SCRIPT = 12000
MAX_TEXT = 48000
MAX_ITEMS = 512
MAX_STEPS = 4000
MAX_WORK = 4000000
RUNTIME = "notes-python-subset-1"

METHODS = {"strip", "lstrip", "rstrip", "lower", "upper", "casefold",
           "replace", "split", "splitlines", "join", "startswith", "endswith"}
CALLS = {"create", "update", "len", "str"}
NODES = (ast.Module, ast.Assign, ast.For, ast.If, ast.Expr, ast.Pass,
         ast.Name, ast.Load, ast.Store, ast.Constant, ast.Subscript, ast.Slice,
         ast.List, ast.Tuple, ast.BinOp, ast.Add, ast.UnaryOp, ast.Not, ast.USub,
         ast.Compare, ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Lt, ast.LtE,
         ast.Gt, ast.GtE, ast.BoolOp, ast.And, ast.Or, ast.Call, ast.keyword,
         ast.Attribute, ast.JoinedStr, ast.FormattedValue)
RESERVED = CALLS | {"documents"}


class ScriptError(plans.OperationError):
    pass


def fail(node, message):
    raise ScriptError(f"Line {getattr(node, 'lineno', 1)}: {message}")


def parse(source):
    source = plans.clean(source, MAX_SCRIPT, "script")
    try:
        tree = ast.parse(source, mode="exec")
    except (SyntaxError, ValueError, RecursionError):
        raise ScriptError("Invalid Python syntax or script too complex.") from None
    for i, node in enumerate(ast.walk(tree)):
        if i >= 1000:
            fail(node, "Script is too complex.")
        if type(node) not in NODES:
            fail(node, f"{type(node).__name__} is not supported.")
        if isinstance(node, ast.Name) and (node.id.startswith("_") or len(node.id)>64):
            fail(node, "Invalid variable name.")
        if isinstance(node, ast.Attribute) and node.attr not in METHODS:
            fail(node, "Only documented string methods are supported.")
        if isinstance(node, ast.Call) and not (isinstance(node.func,ast.Name) and node.func.id in CALLS or isinstance(node.func,ast.Attribute) and node.func.attr in METHODS):
            fail(node, "Only documented SDK functions and string methods are supported.")
        if isinstance(node, (ast.Assign,ast.For)):
            targets=node.targets if isinstance(node,ast.Assign) else [node.target]
            if len(targets)!=1 or not isinstance(targets[0],ast.Name) or targets[0].id in RESERVED:
                fail(node,"Assign to an ordinary variable name only.")
    return tree


class Interpreter:
    def __init__(self, snapshot):
        self.env = {"documents": tuple({"id": n["id"], "title": n["title"],
                                        "content": n["content"]}
                                       for n in snapshot["sources"].values())}
        self.ops = []
        self.steps = MAX_STEPS
        self.work = MAX_WORK

    def charge(self, node, amount=1):
        self.work -= amount
        if self.work < 0:
            fail(node, "Text processing budget exceeded.")

    def step(self, node):
        self.steps -= 1
        if self.steps < 0:
            fail(node, "Script step limit exceeded.")

    def text(self, node, value):
        if type(value) is not str or len(value)>MAX_TEXT:
            fail(node, "Expected text within the size limit.")
        self.charge(node, len(value))
        return value

    def bind(self, target, value):
        if not isinstance(target, ast.Name) or target.id in RESERVED:
            fail(target, "Assign to an ordinary variable name only.")
        if target.id not in self.env and len(self.env)>=64:
            fail(target, "Too many variables.")
        self.env[target.id] = value

    def block(self, statements):
        for n in statements:
            self.step(n)
            if isinstance(n, ast.Assign) and len(n.targets)==1:
                self.bind(n.targets[0], self.expr(n.value))
            elif isinstance(n, ast.For) and not n.orelse:
                values = self.expr(n.iter)
                if type(values) not in (list, tuple) or len(values)>MAX_ITEMS:
                    fail(n, "Loop over documents or a bounded list of values.")
                for v in values:
                    self.step(n)
                    self.bind(n.target,v)
                    self.block(n.body)
            elif isinstance(n, ast.If):
                self.block(n.body if self.expr(n.test) else n.orelse)
            elif isinstance(n, ast.Expr):
                self.expr(n.value)
            elif not isinstance(n, ast.Pass):
                fail(n, "Unsupported statement.")

    def expr(self, n):
        self.step(n)
        if isinstance(n, ast.Constant):
            if type(n.value) is str: return self.text(n,n.value)
            if type(n.value) is bool or n.value is None: return n.value
            if type(n.value) is int and abs(n.value)<=2**63-1: return n.value
        elif isinstance(n, ast.Name):
            if n.id in self.env: return self.env[n.id]
            fail(n,"Unknown variable.")
        elif isinstance(n, (ast.List, ast.Tuple)):
            values = [self.expr(x) for x in n.elts]
            if len(values)>MAX_ITEMS or any(type(x) not in (str,int,bool,type(None)) for x in values):
                fail(n,"Only bounded lists of scalar values are supported.")
            return tuple(values)
        elif isinstance(n, ast.Subscript):
            value=self.expr(n.value)
            if isinstance(n.slice, ast.Slice):
                if type(value) not in (str,list,tuple) or n.slice.step is not None:
                    fail(n,"Unsupported slice.")
                a=self.expr(n.slice.lower) if n.slice.lower else None
                b=self.expr(n.slice.upper) if n.slice.upper else None
                if any(x is not None and type(x) is not int for x in (a,b)):
                    fail(n,"Slice bounds must be integers.")
                result=value[a:b]
                return self.text(n,result) if type(result) is str else result
            key=self.expr(n.slice)
            if ((type(value) is dict and type(key) is str) or
                (type(value) in (str,list,tuple) and type(key) is int)):
                try: return value[key]
                except (KeyError,IndexError): fail(n,"Unknown field or index.")
        elif isinstance(n, ast.BinOp) and isinstance(n.op,ast.Add):
            a,b=self.expr(n.left),self.expr(n.right)
            if type(a) is str and type(b) is str and len(a)+len(b)<=MAX_TEXT:
                return self.text(n,a+b)
            if type(a) is int and type(b) is int and abs(a+b)<=2**63-1: return a+b
            fail(n,"Addition requires bounded text or integers.")
        elif isinstance(n, ast.UnaryOp):
            value=self.expr(n.operand)
            if isinstance(n.op,ast.Not): return not value
            if isinstance(n.op,ast.USub) and type(value) is int: return -value
        elif isinstance(n, ast.BoolOp):
            for child in n.values:
                value=self.expr(child)
                if isinstance(n.op,ast.And) and not value: return value
                if isinstance(n.op,ast.Or) and value: return value
            return value
        elif isinstance(n, ast.Compare) and len(n.ops)==1:
            a,b=self.expr(n.left),self.expr(n.comparators[0]);op=n.ops[0]
            if type(a) not in (str,int,bool,type(None)):
                fail(n,"Only scalar comparisons are supported.")
            if isinstance(op,(ast.In,ast.NotIn)):
                if not (type(a) is str and type(b) is str) and not (type(b) in (tuple,list) and all(type(x) in (str,int,bool,type(None)) for x in b)):
                    fail(n,"Unsupported membership comparison.")
                self.charge(n,len(b) if type(b) is str else sum(len(x) if type(x) is str else 1 for x in b))
                return (a in b) if isinstance(op,ast.In) else (a not in b)
            if type(b) not in (str,int,bool,type(None)): fail(n,"Only scalar comparisons are supported.")
            self.charge(n,sum(len(x) if type(x) is str else 1 for x in (a,b)))
            if isinstance(op,ast.Eq): return a==b
            if isinstance(op,ast.NotEq): return a!=b
            if type(a) is type(b) and type(a) in (str,int):
                if isinstance(op,ast.Lt):return a<b
                if isinstance(op,ast.LtE):return a<=b
                if isinstance(op,ast.Gt):return a>b
                if isinstance(op,ast.GtE):return a>=b
        elif isinstance(n, ast.JoinedStr):
            parts=[]
            length=0
            for part in n.values:
                if isinstance(part,ast.FormattedValue):
                    if part.conversion!=-1 or part.format_spec is not None:
                        fail(part,"No f-string conversion or format specifier.")
                    v=self.expr(part.value)
                    if type(v) not in (str,int,bool,type(None)): fail(part,"Expected scalar.")
                    v=str(v)
                else: v=self.expr(part)
                length+=len(v)
                if length>MAX_TEXT:fail(n,"Text limit exceeded.")
                parts.append(v)
            return self.text(n,"".join(parts))
        elif isinstance(n, ast.Call):
            return self.call(n)
        fail(n,"Unsupported expression.")

    def call(self,n):
        if any(k.arg is None for k in n.keywords):fail(n,"Keyword expansion is not supported.")
        args=[self.expr(a) for a in n.args]
        kw={k.arg:self.expr(k.value) for k in n.keywords}
        if len(kw)!=len(n.keywords):fail(n,"Duplicate keyword.")
        if isinstance(n.func,ast.Name):
            name=n.func.id
            if name=="len" and len(args)==1 and not kw and type(args[0]) in (str,list,tuple):
                return len(args[0])
            if name=="str" and len(args)==1 and not kw and type(args[0]) in (str,int,bool,type(None)):
                return self.text(n,str(args[0]))
            if name=="create" and len(args)==2 and not kw:
                op={"action":"create","title":args[0],"content":args[1]}
            elif name=="update" and len(args)==1 and kw and set(kw)<={"title","content","move"}:
                op={"action":"update","note_id":args[0],**kw}
            else: fail(n,"Unsupported function or arguments.")
            if len(self.ops)>=plans.MAX_OPERATIONS:fail(n,"Too many proposed operations.")
            self.ops.append(op)
            return None
        if not isinstance(n.func,ast.Attribute) or kw:fail(n,"Only documented string methods are supported.")
        value=self.expr(n.func.value)
        if type(value) is not str:fail(n,"String methods require text.")
        name=n.func.attr
        self.charge(n,len(value))
        if name in {"lower","upper","casefold","strip","lstrip","rstrip"} and not args:
            # Dispatch unbound built-in methods from a fixed allowlist.
            return self.text(n,{"lower":str.lower,"upper":str.upper,"casefold":str.casefold,"strip":str.strip,"lstrip":str.lstrip,"rstrip":str.rstrip}[name](value))
        if name=="replace" and len(args)==2 and all(type(x) is str for x in args):
            old,new=args
            self.charge(n,len(old)+len(new))
            if len(value)+value.count(old)*(len(new)-len(old))>MAX_TEXT:
                fail(n,"Replacement would exceed text limit.")
            return self.text(n,value.replace(old,new))
        if name in {"startswith","endswith"} and len(args)==1 and type(args[0]) is str:
            self.charge(n,len(args[0]))
            return (str.startswith if name=="startswith" else str.endswith)(value,args[0])
        if name=="splitlines" and not args:
            result=value.splitlines()
        elif name=="split" and (not args or len(args)==1 and type(args[0]) is str and args[0]):
            self.charge(n,len(args[0]) if args else 0)
            result=value.split(*args)
        elif name=="join" and len(args)==1 and type(args[0]) in (list,tuple) and all(type(x) is str for x in args[0]):
            size=sum(len(x) for x in args[0])+max(0,len(args[0])-1)*len(value)
            if size>MAX_TEXT:fail(n,"Join would exceed text limit.")
            return self.text(n,value.join(args[0]))
        else:fail(n,"Unsupported string method arguments.")
        if len(result)>MAX_ITEMS:fail(n,"Too many list items.")
        return tuple(result)


def interpret(source,snapshot):
    interpreter=Interpreter(snapshot)
    try:
        interpreter.block(parse(source).body)
    except RecursionError:
        raise ScriptError("Script nesting exceeds the limit.") from None
    if not interpreter.ops:raise ScriptError("The script proposed no changes. Edit the script or select different documents.")
    return plans.normalize_operations({"operations":interpreter.ops},snapshot)


def preview(data):
    if not isinstance(data,dict) or set(data) not in ({"note_ids","destination","script","confirm_preview"},{"note_ids","destination","script","confirm_preview","saved_script"}) or data["confirm_preview"] is not True:
        raise ScriptError("Explicitly approve a local script preview.")
    source=plans.clean(data["script"],MAX_SCRIPT,"script")
    plans.lock()
    from .script_library import provenance
    reference=provenance(data["saved_script"],source,"bounded") if "saved_script" in data else {}
    snapshot=plans.capture(data["note_ids"],data["destination"])
    db.session.rollback()
    ops=interpret(source,snapshot)
    return plans.store_plan(snapshot,ops,origin={"kind":"script","runtime":RUNTIME,**reference,
                "script_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest()})


def draft(data):
    """Send instructions only; no selected document context or automatic execution."""
    if not isinstance(data,dict) or set(data)!={"instruction","confirm_send"} or data["confirm_send"] is not True:
        raise ScriptError("Explicitly approve sending script instructions to AI.")
    instruction=plans.clean(data["instruction"],4000,"script instruction")
    from .services import ollama_generate
    raw=ollama_generate(
        "Write a plain Python-syntax Notes document script, no Markdown fences or explanation. "
        "Available: documents (tuple of dicts with id, title, content), create(title, content), "
        "update(id, title=..., content=..., move=True), len, str. Only name assignment, for over bounded lists, "
        "if, scalar comparisons, addition, indexing/slices, simple f-strings and string methods "
        +", ".join(sorted(METHODS))+". No imports, functions, comprehensions, while, files, network or arbitrary calls. "
        "Propose at most 20 operations, one update per selected document. Avoid no-op updates. "
        "Create and move only to the user's preselected destination. Return source code only.\nINSTRUCTION:\n"+instruction,
        system="Generate a draft script only, never claim execution or access to user documents.")
    source=plans.clean(raw,MAX_SCRIPT,"generated script")
    parse(source)
    return {"script":source,"runtime":RUNTIME}
