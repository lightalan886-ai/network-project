function check_cache()
% 对相同输入、相同信道与随机数，交错计时并逐项比较两组结果。
folder = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(folder), 'delta_medium_access'));
N = 4; L = 4000; K = 10; epsilon = 0.05;
lambda = ones(1,N)*0.5/N;
for seed = 1:3
    rng(seed, 'twister');
    trace.arrivals = rand(N, L);
    trace.access = rand(N, L);
    trace.channel = rand(1, L);
    trace.cold_start = false;  % 计算开销对比保留作者的随机启动。
    for cache_on = mod([seed seed+1], 2)
        index = cache_on + 1;
        timer = tic();
        [psi{index}, theta{index}, attempts{index}, solves(index), hits(index)] = ...
            montecarlo_trial(L, N, lambda, epsilon, 'delta', K, 0.17, 0.13, ...
                trace, 'random', cache_on);
        elapsed(index) = toc(timer);
    end
    assert(isequal(psi{1},psi{2}) && isequal(theta{1},theta{2}) && isequal(attempts{1},attempts{2}));
    fprintf('seed=%d solves=%d -> %d hits=%d seconds=%.3f -> %.3f\n', ...
        seed, solves(1), solves(2), hits(2), elapsed(1), elapsed(2));
end
end
