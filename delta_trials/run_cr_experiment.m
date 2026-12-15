function run_cr_experiment(startup, load_level)
% 在相同的到达、接入和信道轨迹上记录首次 ACK 与窗口边界。
assert(any(strcmp(startup, {'cold', 'author'})));
folder = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(folder), 'delta_medium_access'));
N = 8;
if nargin < 2, load_level = 0.5; end
suffix = startup;
if load_level ~= 0.5, suffix = sprintf('%s_r%.3f', startup, load_level); end
epsilon = 0.05;
K = 20;
L = 6000;
warmup = 1000;
window = warmup+1:L;
episode_file = fopen(fullfile(folder, ['cr_episodes_' suffix '.csv']), 'w');
assert(episode_file >= 0);
close_episodes = onCleanup(@() fclose(episode_file));
seed_file = fopen(fullfile(folder, ['cr_seeds_' suffix '.csv']), 'w');
assert(seed_file >= 0);
close_seeds = onCleanup(@() fclose(seed_file));
fprintf(episode_file, 'seed,method,trigger_slot,members,left_boundary,acked,observed_cr_slots,idle,collision,erasure\n');
fprintf(seed_file, 'seed,method,mean_age,over5,attempts_per_slot,cr_slots,phase_after_99\n');
for seed = 1:12
    rng(seed, 'twister');
    trace.arrivals = rand(N, L);
    trace.access = rand(N, L);
    trace.channel = rand(1, L);
    trace.cold_start = strcmp(startup, 'cold');
    for mode = {'random', 'bisect', 'poll'}
        method = mode{1};
        [~, theta, tx, ~, ~, log] = montecarlo_trial(L, N, ...
            ones(1,N)*load_level/N, epsilon, 'delta', K, 0.17, 0.13, trace, method, true);
        before = [0 log.phase_after(1:end-1)];
        triggers = find(before ~= 2 & log.phase_after == 2);
        finishes = find(before == 2 & log.phase_after ~= 2);
        assert(numel(finishes) + (log.phase_after(end) == 2) == numel(triggers));
        assert(all(tx(finishes) == 1 & trace.channel(finishes) > epsilon));
        observed = 0;
        for j = 1:numel(triggers)
            trigger = triggers(j);
            acked = j <= numel(finishes);
            last = L;
            if acked, last = finishes(j); end
            if last <= warmup, continue; end
            slots = max(trigger+1, warmup+1):last;
            count = tx(slots);
            idle = nnz(count == 0);
            collision = nnz(count > 1);
            erasure = nnz(count == 1 & trace.channel(slots) <= epsilon);
            assert(numel(slots) == idle + collision + erasure + acked);
            assert(log.members_at_entry(trigger) >= 1);
            left = trigger < warmup;
            fprintf(episode_file, '%d,%s,%d,%d,%d,%d,%d,%d,%d,%d\n', seed, method, ...
                trigger, log.members_at_entry(trigger), left, acked, numel(slots), idle, collision, erasure);
            observed = observed + numel(slots);
        end
        assert(observed == nnz(before(window) == 2));
        age = theta(:, window);
        fprintf(seed_file, '%d,%s,%.9f,%.9f,%.9f,%d,%d\n', seed, method, ...
            mean(age(:)), mean(age(:)>5), mean(tx(window)), observed, log.phase_after(99));
    end
    fprintf('%s seed %d/12\n', startup, seed);
end
end
