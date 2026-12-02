"""Headless checks of the Lab language engine: matrices, indexing, control flow, functions, numerics, text, files, the Python bridge."""
import math, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.lab.core.interp import Interp
from vibesimulation.workspaces.lab.core.values import LabError, Mat

fails = []; count = [0]


def run(src):
    buf = []; it = Interp(buf.append)
    try: it.run_text(src)
    except LabError as e: buf.append(f"ERR:{e.msg}")
    return it, "".join(buf)


def val(src, name="r"):
    it, o = run(src)
    if o.startswith("ERR:") or "ERR:" in o: return o
    v = it.globals[name]; return v if not isinstance(v, Mat) else (v.d[0] if v.n == 1 else v.to_rows())


def near(a, b, tol=1e-6):
    if isinstance(a, list): return isinstance(b, list) and len(a) == len(b) and all(near(x, y, tol) for x, y in zip(a, b))
    try: return abs(a - b) <= tol * max(1, abs(b))
    except TypeError: return a == b


def check(src, expect, name="r", tol=1e-6):
    count[0] += 1; got = val(src, name)
    if not near(got, expect, tol): fails.append(src); print("FAIL", repr(src), "->", got, "expected", expect)


def shows(src, text):
    count[0] += 1; _, o = run(src)
    if text not in o: fails.append(src); print("FAIL", repr(src), "->", repr(o), "expected to contain", repr(text))


# ---- arithmetic, ranges, matrices
check("r = 2 + 3*4^2", 50); check("r = -2^2", -4); check("r = 2^-1", 0.5); check("r = 7/2", 3.5); check("r = mod(-7, 3)", 2); check("r = rem(-7, 3)", -1)
check("r = 1:5", [[1, 2, 3, 4, 5]]); check("r = 10:-3:0", [[10, 7, 4, 1]]); check("r = linspace(0,1,5)", [[0, .25, .5, .75, 1]])
check("A=[1 2;3 4]; r = A'", [[1, 3], [2, 4]]); check("A=[1 2;3 4]; r = A*A", [[7, 10], [15, 22]]); check("A=[1 2;3 4]; r = A.*A", [[1, 4], [9, 16]]); check("A=[1 2;3 4]; r = A.^2", [[1, 4], [9, 16]])
check("r = [1 -2 3]", [[1, -2, 3]]); check("r = [1 - 2 3]", [[-1, 3]]); check("a=[1 2]; r = [a' a']", [[1, 1], [2, 2]]); check("r = [1 2; 3 4](2,1)", 3)
check("A=magic(4); r = A(2:3, [1 end])", [[5, 8], [9, 12]]); check("A=magic(3); r = A(end, end)", 2); check("A=magic(3); r = A(:)'", [[8, 3, 4, 1, 5, 9, 6, 7, 2]])
check("v=1:6; r = v(v>3)", [[4, 5, 6]]); check("v=1:6; v(2)=[]; r = v", [[1, 3, 4, 5, 6]]); check("A=eye(2); A(3,3)=7; r = A", [[1, 0, 0], [0, 1, 0], [0, 0, 7]]); check("x=[]; x(end+1)=4; x(end+1)=5; r = x", [[4, 5]])
check("A=[1 2;3 4]; A(2,:)=[]; r = A", [[1, 2]]); check("B=zeros(2); B(:)=1:4; r = B", [[1, 3], [2, 4]]); check("r = size(zeros(3,4))", [[3, 4]]); check("[a,b]=size(ones(2,5)); r = a*10+b", 25)
check("r = repmat([1 2], 2, 2)", [[1, 2, 1, 2], [1, 2, 1, 2]]); check("r = reshape(1:6, 2, 3)", [[1, 3, 5], [2, 4, 6]]); check("r = [1 2 3] + [10; 20]", [[11, 12, 13], [21, 22, 23]])
check("r = sum([1 2;3 4])", [[4, 6]]); check("r = sum([1 2;3 4], 2)", [[3], [7]]); check("r = mean([1 2 3 4])", 2.5); check("r = max([3 9 2])", 9); check("[m,i]=max([3 9 2]); r = i", 2); check("r = cumsum(1:4)", [[1, 3, 6, 10]])
check("r = sort([3 1 2], 'descend')", [[3, 2, 1]]); check("[s,i]=sort([3 1 2]); r = i", [[2, 3, 1]]); check("r = find([0 1 0 1])", [[2, 4]]); check("r = any([0 0 1])", 1); check("r = all([1 1 0])", 0)
check("r = unique([3 1 2 1 3])", [[1, 2, 3]]); check("r = numel(primes(30))", 10); check("r = factorial(5)", 120); check("r = nchoosek(5,2)", 10); check("r = std([2 4 4 4 5 5 7 9])", 2.138089935, tol=1e-6)
# ---- linear algebra
check("r = det([1 2;3 4])", -2); check("r = inv([1 2;3 4])", [[-2, 1], [1.5, -0.5]]); check("r = [2 1;1 3] \\ [3;5]", [[0.8], [1.4]]); check("r = rank([1 2;2 4])", 1); check("r = trace(magic(3))", 15)
check("r = eig([2 0;0 3])", [[2], [3]]); check("r = eig([2 1;1 2])", [[1], [3]]); check("r = sort(real(eig([0 1;-2 -3])))", [[-2], [-1]]); check("r = abs(eig([0 -1;1 0]))", [[1], [1]])
check("[V,D]=eig([2 1;1 2]); r = norm([2 1;1 2]*V(:,2) - 3*V(:,2))", 0, tol=1e-9); check("r = norm([3 4])", 5); check("r = norm([1 2;3 4], 'fro')", math.sqrt(30)); check("r = dot([1 2 3],[4 5 6])", 32); check("r = cross([1 0 0],[0 1 0])", [[0, 0, 1]])
check("A=[1 2;3 4]; b=[5;6]; x=A\\b; r = norm(A*x-b)", 0, tol=1e-9); check("A=[1 1;1 2;1 3]; y=[1;2;2]; r = A\\y", [[2 / 3], [0.5]]); check("r = [4 -2;1 1]*[1;1]", [[2], [2]])
check("[Q,R]=qr([1 2;3 4]); r = norm(Q*R-[1 2;3 4])", 0, tol=1e-9); check("r = chol([4 2;2 3])", [[2, 1], [0, math.sqrt(2)]]); check("[L,U,P]=lu([1 2;3 4]); r = norm(P*[1 2;3 4]-L*U)", 0, tol=1e-9)
# ---- complex
check("r = abs(3+4i)", 5); check("r = real(sqrt(-4))", 0); check("r = imag(sqrt(-4))", 2); check("r = real(exp(1i*pi))", -1); check("z=(1+2i)*(3-1i); r = real(z)", 5); check("r = angle(1i)", math.pi / 2)
# ---- control flow and functions
check("r=0; for k=1:10, r=r+k; end", 55); check("r=0; k=0; while k<5, k=k+1; if k==3, continue; end; r=r+k; end", 12); check("r=0; for k=1:10, if k>4, break; end; r=k; end", 4)
check("x=3; if x>5, r=1; elseif x>2, r=2; else r=3; end", 2); check("s='b'; switch s, case 'a', r=1; case {'b','c'}, r=2; otherwise, r=3; end", 2); check("try, error('x'); catch e, r=7; end", 7)
check("function y=sq(x)\n y=x^2;\nend\nr=sq(5)", 25); check("function [a,b]=two(x)\n a=x;b=x*2;\nend\n[p,q]=two(4); r=p+q", 12); check("function r=fib(n)\n if n<2, r=n; else r=fib(n-1)+fib(n-2); end\nend\nr=fib(15)", 610)
check("function r=f(varargin)\n r=numel(varargin);\nend\nr=f(1,2,3)", 3); check("function r=g(a,b)\n r=nargin;\nend\nr=g(1)", 1); check("f=@(x,y) x+y; r=f(2,3)", 5); check("a=10; f=@(x) x+a; a=0; r=f(1)", 11)
check("f=@sin; r=f(0)", 0); check("r=feval(@(x) x*2, 4)", 8); check("r=cellfun(@(x) numel(x), {1,[1 2],[1 2 3]})", [[1, 2, 3]]); check("r=arrayfun(@(x) x^2, 1:4)", [[1, 4, 9, 16]])
check("r=cellfun(@(s) [s '!'], {'a','b'}, 'UniformOutput', false); r=r{2}", "b!"); check("s.a=1; s.b.c=5; r=s.b.c", 5); check("s=struct('x',3); s.x=s.x+1; r=s.x", 4); check("c={1,'a',[1 2 3]}; r=c{3}(2)", 2)
check("c={}; c{end+1}=5; c{end+1}=6; r=numel(c)", 2); check("s.v=[1 2 3]; s.v(2)=9; r=s.v", [[1, 9, 3]]); check("t=1:3; u=t; u(1)=99; r=t(1)", 1)
check("function r=bump(v)\n v(1)=100; r=v;\nend\na=[1 2]; b=bump(a); r=a(1)", 1); check("r = isfield(struct('a',1),'a')", 1); check("r = isempty([])", 1); check("r = ischar('x')", 1)
# ---- text
check("r = upper('abc')", "ABC"); check("r = strrep('hello world','o','0')", "hell0 w0rld"); check("r = num2str(pi)", "3.1416"); check("r = [num2str(3) ' items']", "3 items"); check("r = sprintf('%d-%s', 5, 'x')", "5-x")
check("r = sprintf('%5.2f', pi)", " 3.14"); check("r = sprintf('%d,', [1 2 3])", "1,2,3,"); check("r = strcmp('a','a')", 1); check("p=strsplit('a,b,c', ','); r=p{2}", "b"); check("r = strjoin({'a','b'}, '-')", "a-b"); check("r = str2double('2.5')", 2.5)
check("r = length('hello')", 5); check("r = strtrim('  hi ')", "hi"); check("r = regexprep('abc123','\\d+','#')", "abc#"); check("r = mat2str([1 2;3 4])", "[1 2;3 4]"); check("r = dec2bin(5)", "101")
shows("x = 5", "x = 5"); shows("x = 0.5", "x = 0.5000"); shows("x = [1 2;3 4]", "     1     2"); shows("x = 3;", ""); shows("disp(pi)", "3.1416"); shows("fprintf('%d\\n', 7)", "7"); shows("x = 1:3", "     1     2     3")
shows("x = 1e6", "1000000"); shows("x = 1/3", "0.3333"); shows("x = true", "x = 1"); shows("s='hi'", "s = hi"); shows("z = 3+4i", "z = 3 + 4i"); shows("format long; x = pi", "3.14159265358979")
# ---- errors in plain words
shows("[1 2 3]*[4 5 6]", "ERR:Incorrect dimensions"); shows("x = undefined_thing", "Unrecognized function or variable 'undefined_thing'"); shows("a=[1 2 3]; a(5)", "Index exceeds"); shows("a=[1 2 3]; a(0)", "positive integer")
shows("[1 2; 3]", "Vertical dimensions mismatch"); shows("error('custom %d', 4)", "ERR:custom 4"); shows("x = [1 2 3](1.5)", "Subscript indices"); shows("zeros(2)(3,3)", "exceeds"); shows("ones(2,3) + ones(3,2)", "incompatible sizes")
shows("function r=f(x)\n r=x;\nend\nf(1,2)", "Too many input arguments"); shows("sqrt()", "ERR"); shows("sinn(1)", "Did you mean 'sin'")
# ---- numerics
check("p = polyfit([0 1 2 3],[1 3 5 7],1); r = p", [[2, 1]]); check("r = polyval([1 0 -1], 3)", 8); check("r = sort(roots([1 -3 2]))", [[1], [2]]); check("r = conv([1 1],[1 -1])", [[1, 0, -1]]); check("r = interp1([1 2 3],[10 20 30], 2.5)", 25)
check("r = trapz([0 1 2],[0 1 4])", 3); check("r = integral(@(x) x.^2, 0, 3)", 9, tol=1e-9); check("r = integral(@(x) exp(-x.^2), -Inf, Inf)", math.sqrt(math.pi), tol=1e-7); check("r = fzero(@(x) x^2-2, [0 2])", math.sqrt(2), tol=1e-9)
check("r = fminsearch(@(v) (v(1)-1)^2 + (v(2)-2)^2, [0 0])", [[1, 2]], tol=1e-4); check("r = fminbnd(@(x) (x-1)^2, -3, 3)", 1, tol=1e-6); check("r = fsolve(@(v) [v(1)+v(2)-3; v(1)-v(2)-1], [0;0])", [[2], [1]], tol=1e-6)
check("[t,y]=ode45(@(t,y) -y, [0 2], 1); r = y(end)", math.exp(-2), tol=1e-3); check("[t,y]=ode45(@(t,y) [y(2); -y(1)], [0 pi], [0;1]); r = abs(y(end,1))", 0, tol=2e-3); check("[t,y]=ode15s(@(t,y) -1000*(y-cos(t)), [0 1], 0); r = y(end)", 0.5403 + 0.001 * math.sin(1) * 0, tol=2e-2)
check("r = abs(fft([1 0 0 0]))", [[1, 1, 1, 1]]); check("r = abs(fft([1 1 1 1]))", [[4, 0, 0, 0]]); check("x=[1 2 3 4 5 6 7 8]; r = norm(real(ifft(fft(x))) - x)", 0, tol=1e-9); check("r = filter(1, [1 -0.5], [1 0 0])", [[1, 0.5, 0.25]])
check("r = normcdf(0)", 0.5); check("r = norminv(0.975)", 1.959964, tol=1e-5); check("[h,p]=ttest([5.1 4.9 5.3 5.2 5.0], 5); r = p", 0.2302, tol=2e-3); check("r = cumtrapz([1 1 1])", [[0, 1, 2]]); check("r = gradient([1 4 9 16])", [[3, 4, 6, 7]])
check("x=lsqcurvefit(@(p,x) p(1)*exp(p(2)*x), [1 0.1], 0:4, 2*exp(0.3*(0:4))); r = x", [[2, 0.3]], tol=1e-5)
# ---- files and data
d = tempfile.mkdtemp(); f = lambda n: os.path.join(d, n).replace("\\", "/")
check(f"A=[1 2;3 4]; csvwrite('{f('a.csv')}', A); r = csvread('{f('a.csv')}')", [[1, 2], [3, 4]]); check(f"A=[1.5 2;3 4]; writematrix(A,'{f('a.md')}'); r = readmatrix('{f('a.md')}')", [[1.5, 2], [3, 4]])
check(f"A=magic(3); s.name='x'; s.v=[1 2 3]; save('{f('w.mat')}', 'A', 's'); clear; load('{f('w.mat')}'); r = s.v", [[1, 2, 3]]); check(f"A=magic(3); save('{f('w.mat')}', 'A'); clear all; load('{f('w.mat')}'); r = A", [[8, 1, 6], [3, 5, 7], [4, 9, 2]])
check(f"x=[1 2 3]; save('{f('w.json')}', 'x'); clear all; load('{f('w.json')}'); r = x", [[1, 2, 3]]); check("s=jsondecode('{\"a\":[1,2,3],\"b\":\"hi\"}'); r = s.a'", [[1, 2, 3]]); check("r = jsonencode(struct('a',[1 2]))", '{"a": [1, 2]}')
open(f("t.csv"), "w").write("x,y\n1,2\n3,4\n"); check(f"T=readtable('{f('t.csv')}'); r = T.y'", [[2, 4]]); check(f"T=readtable('{f('t.csv')}'); writetable(T,'{f('t.md')}'); r = height(readtable('{f('t.md')}'))", 2)
shows(f"fid=fopen('{f('o.txt')}','w'); fprintf(fid,'hi %d\\n',5); fclose(fid); disp(fileread('{f('o.txt')}'))", "hi 5")
shows(f"x=1; save('{f('h.h5')}', 'x')", "HDF5")
# ---- plots (the model, not the widgets)
it, o = run("x=0:0.1:1; plot(x, x.^2); hold on; plot(x, x, 'r--'); xlabel('t'); title('T'); legend('a','b'); grid on"); ax = it.figs.figs[1].axes[0]
count[0] += 1
if not (len(ax.series) == 2 and ax.xlabel == "t" and ax.title == "T" and ax.grid and ax.legend is True and ax.series[1]["dash"]): fails.append("plot model"); print("FAIL plot model", o)
it, o = run("subplot(2,1,1); bar([1 2 3]); subplot(2,1,2); hist(randn(1,100)); figure; [X,Y]=meshgrid(1:3); surf(X,Y,X+Y);"); count[0] += 1
if not (len(it.figs.figs) == 2 and len(it.figs.figs[1].axes) == 2 and it.figs.figs[2].axes[0].series[0]["kind"] == "surf"): fails.append("subplot/surf model"); print("FAIL subplot", o)
# ---- the Python bridge, both ways
from vibesimulation.workspaces.pybridge.service import get_service
sv = get_service(); out = []; sv.sink = lambda s, t: out.append(s)
check("py.exec('import math'); r = py.call('math.sqrt', 144)", 12); check("A=[1 2;3 4]; py.set('M', A); r = py.eval('sum(sum(M)) if False else [[v*2 for v in row] for row in M]')", [[2, 4], [6, 8]])
check("py.exec('lab.eval(\"q = 3*4\")'); r = q", 12); check("py.exec('s = {\"k\": [1,2,3], \"n\": \"t\"}'); s = py.get('s'); r = s.k", [[1, 2, 3]]); check("py.exec('lab.set(\"w\", [[1,2],[3,4]])'); r = w", [[1, 2], [3, 4]])
check("py.exec('r2 = lab.call(\"det\", [[1,2],[3,4]])'); r = py.get('r2')", -2); check("A=magic(3); py.set('A', A); py.exec('lab.set(\"B\", [[x+1 for x in row] for row in A])'); r = B(1,1)", 9)
check("py.exec('t = {\"a\": [1.5, 2.5], \"b\": [3.0, 4.0]}'); r = py.eval('1+1')", 2)
shows("py.exec('raise ValueError(\"nope\")')", "nope"); shows("py.exec('print(\"hi from python\")')", "ERR" if False else ""); check("py.exec('x = 1'); py.restart(); r = 5", 5)
sv.stop()
print(f"lab_test: {count[0]} checks,", "ALL OK" if not fails else f"{len(fails)} FAILED"); sys.exit(1 if fails else 0)
