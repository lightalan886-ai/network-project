% 用作者的公开仿真器比较 DELTA 和轮询。兼容 GNU Octave、MATLAB。
project_dir = fileparts(mfilename('fullpath'));
addpath(fullfile(project_dir, 'delta_medium_access'));

N = 4;
L = 6000;
warmup = 1000;
epsilon = 0.05;
K = 10;
age_limit = 5;
seeds = [11, 22, 33];
protocols = {'round_robin', 'delta'};

for offered_load = [0.1, 0.5]
    lambda = ones(1, N) * (offered_load / N);
    fprintf('\nOffered load = %.2f\n', offered_load);
    fprintf('N=%d L=%d warmup=%d K=%d epsilon=%.2f\n', N, L, warmup, K, epsilon);
    fprintf('protocol     seed   mean_AoII   P(AoII>%d)\n', age_limit);
    for j = 1:numel(protocols)
        stats = zeros(numel(seeds), 2);
        for i = 1:numel(seeds)
            rng(seeds(i), 'twister');
            % 最后两个数字是其他随机接入基线的参数，DELTA 和轮询均不读取。
            [~, theta] = montecarlo(L, N, lambda, epsilon, protocols{j}, K, 0.17, 0.13);
            observed = theta(:, (warmup + 1):end);
            stats(i, :) = [mean(observed(:)), mean(observed(:) > age_limit)];
            fprintf('%-11s %5d %11.4f %12.4f\n', protocols{j}, seeds(i), stats(i, :));
        end
        fprintf('%-11s  mean %11.4f %12.4f\n', protocols{j}, mean(stats, 1));
    end
end
