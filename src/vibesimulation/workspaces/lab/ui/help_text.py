LAB_HELP = """LAB: a MATLAB-style workspace (own engine, runs in Python)

TYPE IN THE COMMAND LINE or write a script above and press Run (F5).  ; at the end hides the result.  Up/Down recall earlier lines.
%% on its own line starts a section; Ctrl+Enter runs the section the cursor is in.  Click the margin to set a breakpoint; Debug (F6) stops on the first line.

BASICS      x = 3;  A = [1 2; 3 4];  v = 1:5;  v(end);  A(2,:);  A'  A*B  A.*B  A\\b  A.^2   1i, pi, e, Inf, NaN, eps
MATRICES    zeros ones eye rand randn magic linspace logspace repmat reshape diag triu tril kron meshgrid size length numel
            det inv rank trace norm eig svd lu qr chol null pinv expm cond cross dot
CONTROL     if/elseif/else  for  while  switch/case  try/catch  break continue return    function [a,b] = f(x) ... end    f = @(x) x.^2
ARRAYS      sum prod cumsum cumprod mean median std var min max sort find any all unique diff fliplr flipud circshift isempty
MATHS       sin cos tan asin acos atan atan2 sinh cosh tanh exp log log2 log10 sqrt abs sign floor ceil round fix mod rem gamma factorial erf gcd lcm primes
TEXT        disp fprintf sprintf num2str str2num strcat strsplit strjoin upper lower strrep strtrim strcmp regexprep
DATA        struct  s.a = 1   cell  c{2}   table  T.col   fieldnames isfield cellfun arrayfun
PLOTS       plot scatter bar hist stem area fplot  xlabel ylabel title legend grid hold axis xlim ylim subplot figure  surf mesh contour quiver
NUMERICS    polyfit polyval roots conv interp1 trapz cumtrapz gradient integral fzero fminsearch fminbnd fsolve lsqcurvefit
            ode45 ode23 ode15s (stiff)   fft ifft filter   normpdf normcdf norminv ttest ttest2 prctile
FILES       readmatrix readtable writematrix writetable csvread csvwrite save load (.mat .json .md .txt) jsonencode jsondecode fileread fopen fprintf fclose
PYTHON      py.eval('np.sum([1,2,3])')   py.exec('x = 5')   py.call('math.sqrt', 2)   py.run('script.py')   py.set('name', value)  py.get('name')
            (needs the Python tab's engine; starts by itself)   From Python:  lab.get('A')   lab.set('A', [[1,2],[3,4]])   lab.eval('B = A*2')   lab.call('det', A)
"""
