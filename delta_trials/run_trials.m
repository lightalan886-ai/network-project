function run_trials(N, seeds, L, loads, epsilon, K, destination)
% 从本目录运行 run_trials(4) 或 run_trials(8)。每个种子对应一条公共轨迹。
if nargin < 2, seeds = 1:12; end
if nargin < 3, L = 6000; end
if nargin < 4, loads = [0.1 0.5 0.8]; end
if nargin < 5, epsilon = 0.05; end
if nargin < 6, K = round(2.5*N); end
folder = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(folder), 'delta_medium_access'));
warmup = 1000;
assert(L > warmup);
extended = nargin >= 7;
if ~extended, destination = fullfile(folder, sprintf('trials_N%d.csv', N)); end
fid = fopen(destination, 'w');
assert(fid >= 0);
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, 'N,load,seed,method,mean_age,over5,collision,idle,attempts_per_slot');
if extended, fprintf(fid, ',epsilon,K,L,warmup,worst_node_over5'); end
fprintf(fid, '\n');
for load_level = loads
    for seed = seeds
        rng(seed, 'twister');
        trace.arrivals = rand(N, L);
        trace.access = rand(N, L);
        trace.channel = rand(1, L);
        trace.cold_start = true;  % 统一从已知的全正常状态启动。
        for mode = {'random', 'poll', 'bisect', 'round_robin'}
            method = mode{1};
            protocol = 'delta';
            if strcmp(method, 'round_robin'), protocol = method; end
            [~, theta, tx] = montecarlo_trial(L, N, ones(1,N)*load_level/N, ...
                epsilon, protocol, K, 0.17, 0.13, trace, method, true);
            age = theta(:, warmup+1:end);
            count = tx(warmup+1:end);
            fprintf(fid, '%d,%.6g,%d,%s,%.9f,%.9f,%.9f,%.9f,%.9f', ...
                N, load_level, seed, method, mean(age(:)), mean(age(:)>5), ...
                mean(count>1), mean(count==0), mean(count));
            if extended
                fprintf(fid, ',%.6g,%d,%d,%d,%.9f', epsilon, K, L, warmup, max(mean(age>5, 2)));
            end
            fprintf(fid, '\n');
        end
    end
    fprintf('Completed N=%d, load=%.1f\n', N, load_level);
end
end
