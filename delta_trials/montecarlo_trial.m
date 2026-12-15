function [psi, theta, attempts, solved, hits, cr_log, monitor] = montecarlo_trial(L, N, lambda, epsilon, tx_method, K, p1, p2, trace, retry, cache_on)
% 基于作者的 GPLv3 montecarlo.m。实验扩展仅用于 DELTA 和轮询。
% trace 提供按时隙共享的到达、信道和接入随机数。
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%                                                                         %
%                          function: montecarlo                           %
%           author: Federico Chiariotti (chiariot@dei.unipd.it)           %
%                             license: GPLv3                              %
%                                                                         %
%                                                                         %
%                                                                         %
% Runs a Monte Carlo simulation with the desired protocol                 %
%                                                                         %
% Inputs:                                                                 %
% -L:           the number of steps to simulate [scalar]                  %
% -N:           the number of nodes [scalar]                              %
% -lambda:      the generation rate for each node [1 x N]                 %
% -epsilon:     the wireless channel error probability [scalar]           %
% -tx_method:   the selected protocol [string]                            %
% -K:           number of cleared slots in BT [scalar]                    %
% -p1:          alpha for ZW/GZW/LZW [scalar]                             %
% -p2:          beta for GZW/LZW [scalar]                                 %
%                                                                         %
% Outputs:                                                                %
% -psi:         the maximum AoII for all nodes, step by step [N x L]      %
% -theta:       the real AoII for all nodes, step by step [N x L]         %
%                                                                         %
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

% Initialize auxiliary variables
psi = zeros(N, L);
theta = zeros(N, L);
state = ones(1, N);
coll = 0;
coll_sequence = 0;
colliders = zeros(1, N);
collider_belief = zeros(1, N);
collision_steps = zeros(1, N);
tx_prob = 0;
attempts = zeros(1, L);
prob_table = NaN(K+1, N);
solved = 0;
hits = 0;
lo = 1;
hi = N;
offset = 0;
node_ids = (0:N-1)';
record_cr = nargout >= 6;
record_mode = nargout >= 7;
if record_mode
    monitor.polling = false(1,L);
    monitor.feedback = zeros(1,L); % 0 空闲，1 ACK，2 NACK
end
hybrid = any(strcmp(retry, {'random_switch', 'bisect_switch'}));
if hybrid
    assert(strcmp(tx_method,'delta') && trace.cold_start);
    retry = strrep(retry, '_switch', '');
    if isfield(trace,'exit_rule')
        selector = delta_switch_init(trace.switch_window,trace.exit_rule);
    else
        selector = delta_switch_init(trace.switch_window);
    end
end
silent_rr = strcmp(tx_method, 'alarm_rr');
fixed_rr = strcmp(tx_method, 'round_robin');
dynamic = isfield(trace,'arrival_probability');
if dynamic
    assert(numel(trace.arrival_probability) == L && all(trace.arrival_probability >= 0 & trace.arrival_probability <= 1));
end
if record_cr
    cr_log.phase_after = zeros(1, L);
    cr_log.members_at_entry = zeros(1, L);
end

% Compute threshold
threshold = exp(K * log(1 - mean(lambda)));

for l = 1 : L
    entering_phase = coll;
    % Update public max AoII and private AoII
    if (l > 1)
        psi(:, l) = psi(:, l - 1) + 1;
        theta(:, l) = theta(:, l - 1) + (state' == 2);
    end
    arrival_rate = lambda;
    if dynamic
        arrival_rate = trace.arrival_probability(l);
    end
    if silent_rr || (hybrid && selector.polling)
        owner = 1 + mod(l,N);
        attempts(l) = state(owner) == 2;
        if ~attempts(l)
            feedback = 0;
            psi(owner,l) = 0;
        elseif trace.channel(l) > epsilon
            feedback = 1;
            state(owner) = 1;
            theta(owner,l) = 0;
            psi(owner,l) = 0;
        else
            feedback = 2;
        end
        if record_mode
            monitor.polling(l) = true;
            monitor.feedback(l) = feedback;
        end
        if hybrid
            selector = delta_switch_step(selector, feedback, 0, N);
            if ~selector.polling
                coll = 0;
                coll_sequence = 0;
                colliders(:) = 0;
                collision_steps(:) = 0;
                lo = 1;
                hi = N;
                offset = 0;
            end
        end
        state = min(2, state + (trace.arrivals(:,l)' < arrival_rate));
        continue
    end
    % Transmission
    tx_ind = [];
    if (strcmp(tx_method, 'zero_wait'))
        % Run ZW algorithm
        tx = theta(:, l) > 0;
        tx = tx .* (rand(N, 1) < p1);
        tx_ind = find(tx);
    end
    if (strcmp(tx_method, 'zero_wait_local'))
        % Run LZW algorithm
        tx = theta(:, l) > 0;
        for n = 1 : N
            p = p1;
            if(colliders(n) > 0)
                p = p2;
            end
            tx(n) = tx(n) * (rand < p);
        end
        tx_ind = find(tx);
    end
    if (strcmp(tx_method, 'zero_wait_global'))
        % Run GZW algorithm
        tx = theta(:, l) > 0;
        p = p1;
        if (coll == 2)
            p = p2;
        end
        tx = tx .* (rand(N, 1) < p);
        tx_ind = find(tx);
    end
    if (strcmp(tx_method, 'delta'))
        % Run DELTA
        if (l < 100 && ~trace.cold_start)
            % First 100 steps: random transmission (hot start)
            tx = trace.access(:, l)' < 1 / N;
            if (sum(tx) == 1)
                tx_ind = find(tx, 1);
            end
        else
            if (coll == 0)
                if (max(psi(:, l)) == 1)
                    % ZW phase
                    collision_steps = ones(1, N);
                    tx = state - 1;
                else
                    % BT phase
                    p_tx = zeros(N, 1);
                    for n = 1 : N
                        if (theta(n, l) > 0)
                            p_tx(n) = 1;
                            % Compute belief
                            for j = 1 : N
                                if (j ~= n && psi(j, l) >= theta(n, l))
                                    p_tx(n) = p_tx(n) * (1 - lambda(j)) ^ (psi(j, l) - theta(n, l) + 1);
                                end
                            end
                        end
                    end
                    if (sum(psi(:, l)) <= K)
                        % Reset to ZW phase
                        collision_steps = ones(1, N) * floor(K / N);
                    else
                        % Count possible collision steps
                        maxage = max(psi(:, l));
                        new_age = psi(:, l);
                        while (sum(psi(:, l)) - sum(new_age) < K)
                            maxage = maxage - 1;
                            new_age = min(psi(:, l), maxage);
                        end
                        collision_steps = psi(:, l) - new_age;
                    end
                    tx = p_tx > threshold;
                end
            else
                if (coll == 1)
                    %CE phase
                    tx = colliders';
                else
                    % CR phase
                    if strcmp(retry, 'bisect')
                        % 首次成功前，只考查当前还可能含有竞争者的区间。
                        mid = floor((lo + hi) / 2);
                        rank = mod(node_ids - offset, N) + 1;
                        tx = colliders' & rank >= lo & rank <= mid;
                    elseif strcmp(retry, 'poll')
                        tx = colliders' & node_ids == mod(l - 1, N);
                    else
                        steps = max(collision_steps);
                        nodes = N - coll_sequence;
                        if cache_on && ~isnan(prob_table(steps+1, nodes))
                            tx_prob = prob_table(steps+1, nodes);
                            hits = hits + 1;
                        else
                            active = 1 - (1 - mean(lambda)) ^ steps;
                            tx_prob = optimize_cr(active, epsilon, nodes, 0.0001);
                            solved = solved + 1;
                            if cache_on
                                prob_table(steps+1, nodes) = tx_prob;
                            end
                        end
                        tx = colliders' .* (trace.access(:, l) < tx_prob);
                    end
                end
            end
            tx_ind = find(tx);
            % Correct maximum AoII
            if (coll == 0)
                if (sum(psi(:, l)) <= K)
                    psi(:, l) = zeros(N, 1);
                else
                    maxage = max(psi(:, l));
                    new_age = psi(:, l);
                    while (sum(psi(:, l)) - sum(new_age) < K)
                        maxage = maxage - 1;
                        new_age = min(psi(:, l), maxage);
                    end
                    psi(:, l) = min(psi(:, l), maxage + 1);
                end
            end
        end
    end
    if (strcmp(tx_method, 'delta+'))
        % Run DELTA+
        if (l < 100)
            % First 100 steps: random transmission (hot start)
            tx = rand(1, N) < 1 / N;
            if (sum(tx) == 1)
                tx_ind = find(tx, 1);
            end
        else
            if (coll == 0)
                if (max(psi(:, l)) == 1)
                    % ZW phase
                    collision_steps = ones(1, N);
                    tx = state - 1;
                else
                    % BT phase
                    p_tx = zeros(N, 1);
                    for n = 1 : N
                        if (theta(n, l) > 0)
                            p_tx(n) = 1;
                            % Compute belief
                            for j = 1 : N
                                if (j ~= n && psi(j, l) >= theta(n, l))
                                    p_tx(n) = p_tx(n) * (1 - lambda(j)) ^ (psi(j, l) - theta(n, l) + 1);
                                end
                            end
                        end
                    end
                    if (sum(psi(:, l)) <= K)
                        % Reset to ZW phase
                        collision_steps = ones(1, N) * floor(K / N);
                    else
                        % Count possible collision steps
                        maxage = max(psi(:, l));
                        new_age = psi(:, l);
                        while (sum(psi(:, l)) - sum(new_age) < K)
                            maxage = maxage - 1;
                            new_age = min(psi(:, l), maxage);
                        end
                        collision_steps = psi(:, l) - new_age;
                    end
                    tx = p_tx > threshold;
                end
            else
                if (coll == 1)
                    %CE phase
                    tx = colliders';
                else
                    % CR phase
                    tx_prob = optimize_cr_belief(collider_belief, 0.0001);
                    tx = colliders' .* (rand(N, 1) < tx_prob);
                end
            end
            tx_ind = find(tx);
            % Correct maximum AoII
            if (coll == 0)
                if (sum(psi(:, l)) <= K)
                    psi(:, l) = zeros(N, 1);
                else
                    maxage = max(psi(:, l));
                    new_age = psi(:, l);
                    while (sum(psi(:, l)) - sum(new_age) < K)
                        maxage = maxage - 1;
                        new_age = min(psi(:, l), maxage);
                    end
                    psi(:, l) = min(psi(:, l), maxage + 1);
                end
            end
        end
    end
    if (strcmp(tx_method, 'max_age'))
        % Run MAF algorithm
        [~, tx] = max(psi(:, l));
        tx_ind = tx(1);
    end
    if (strcmp(tx_method, 'round_robin'))
        % Run RR algorithm
        tx_ind = 1 + mod(l, N);
    end
    % CE successful: no transmission
    if (coll == 1 && isempty(tx_ind))
        coll = 0;
        coll_sequence = 0;
    end
    % CR: no transmission
    if (coll == 2 && isempty(tx_ind))
        % Update belief over number of colliders
        if (strcmp(tx_method, 'delta+'))
            collider_belief = update_belief(collider_belief, 2, tx_prob, epsilon);
        end
    end

    % Only one transmitter
    if (isscalar(tx_ind))
        if (trace.channel(l) > epsilon)
            % Successful transmission
            state(tx_ind) = 1;
            psi(tx_ind, l) = 0;
            theta(tx_ind, l) = 0;
            coll = max(0, coll - 1);
            colliders(tx_ind) = 0;
            coll_sequence = 0;
            if (coll == 2)
                % Update belief over number of colliders
                if (strcmp(tx_method, 'delta+'))
                    collider_belief = update_belief(collider_belief, 0, tx_prob, epsilon);
                end
            end
        else
            % Wireless channel error: NACK
            colliders(tx_ind) = 1;
            if (coll == 0)
                % Initialize belief over number of colliders
                if (strcmp(tx_method, 'delta+'))
                    if (max(psi(:, l)) == 1)
                        collider_belief(1) = epsilon * N * mean(lambda) * (1 - mean(lambda)) ^ (N - 1);
                        for c = 2 : N
                            collider_belief(c) = nchoosek(N, c) * mean(lambda) ^ c * (1 - mean(lambda)) ^ (N - c);
                        end
                        collider_belief = collider_belief / sum(collider_belief);
                    else
                        % Count possible collision steps
                        maxage = max(psi(:, l));
                        new_age = psi(:, l);
                        while (sum(psi(:, l)) - sum(new_age) < K)
                            maxage = maxage - 1;
                            new_age = min(psi(:, l), maxage);
                        end
                        collision_steps = psi(:, l) - new_age;
                        % Evaluate transmission probability in BT
                        active = 1 - (1 - mean(lambda)) ^ (max(collision_steps));
                        Na = length(find(psi(:, l) > max(psi(:, l)) - collision_steps));
                        collider_belief(1) = epsilon * Na * mean(active) * (1 - mean(active)) ^ (N - 1);
                        for c = 2 : Na
                            collider_belief(c) = nchoosek(Na, c) * mean(active) ^ c * (1 - mean(active)) ^ (Na - c);
                        end
                        collider_belief = collider_belief / sum(collider_belief);
                    end
                end
            end
            if (coll == 1)
                coll_sequence = coll_sequence + 1;
                % Update belief over number of colliders
                if (strcmp(tx_method, 'delta+'))
                    collider_belief = update_belief(collider_belief, 1, 1, epsilon);
                end
            end
            if (coll == 2)
                % Update belief over number of colliders
                if (strcmp(tx_method, 'delta+'))
                    collider_belief = update_belief(collider_belief, 1, tx_prob, epsilon);
                end
            end
            coll = 2;
        end
    end
    % More than one transmitter: NACK
    if (length(tx_ind) > 1)
        colliders(tx_ind) = 1;
        if (coll == 0)
            % Initialize belief over number of colliders
            if (strcmp(tx_method, 'delta+'))
                if (max(psi(:, l)) == 1)
                    collider_belief(1) = epsilon * N * mean(lambda) * (1 - mean(lambda)) ^ (N - 1);
                    for c = 2 : N
                        collider_belief(c) = nchoosek(N, c) * mean(lambda) ^ c * (1 - mean(lambda)) ^ (N - c);
                    end
                    collider_belief = collider_belief / sum(collider_belief);
                else
                    % Count possible collision steps
                    maxage = max(psi(:, l));
                    new_age = psi(:, l);
                    while (sum(psi(:, l)) - sum(new_age) < K)
                        maxage = maxage - 1;
                        new_age = min(psi(:, l), maxage);
                    end
                    collision_steps = psi(:, l) - new_age;
                    % Evaluate transmission probability in BT
                    active = 1 - (1 - mean(lambda)) ^ (max(collision_steps));
                    Na = length(find(psi(:, l) > max(psi(:, l)) - collision_steps));
                    collider_belief(1) = epsilon * Na * mean(active) * (1 - mean(active)) ^ (N - 1);
                    for c = 2 : Na
                        collider_belief(c) = nchoosek(Na, c) * mean(active) ^ c * (1 - mean(active)) ^ (Na - c);
                    end
                    collider_belief = collider_belief / sum(collider_belief);
                end
            end
        end
        if (coll == 1)
            coll_sequence = coll_sequence + 1;
            % Update belief over number of colliders
            if (strcmp(tx_method, 'delta+'))
                collider_belief = update_belief(collider_belief, 1, 1, epsilon);
            end
        end
        if (coll == 2)
            % Update belief over number of colliders
            if (strcmp(tx_method, 'delta+'))
                collider_belief = update_belief(collider_belief, 1, tx_prob, epsilon);
            end
        end
        coll = 2;
    end
    % Update system state (anomaly generation)
    attempts(l) = numel(tx_ind);
    % 随机启动期不做分组探测。若结束时已有待重传者，从完整区间接手。
    if ~trace.cold_start && l == 99 && coll == 2 && strcmp(retry, 'bisect')
        lo = 1;
        hi = N;
        offset = mod(l, N);
    end
    if record_cr
        cr_log.phase_after(l) = coll;
        if entering_phase ~= 2 && coll == 2
            cr_log.members_at_entry(l) = nnz(colliders);
        end
    end
    if (trace.cold_start || l >= 100) && strcmp(retry, 'bisect') && coll == 2
        if entering_phase ~= 2
            lo = 1;
            hi = N;
            offset = mod(l, N);
        elseif isempty(tx_ind)
            % 公共反馈为空闲，已试半区没有竞争者。
            lo = mid + 1;
            assert(lo <= hi);
        else
            % 公共反馈为 NACK，已试半区至少有一个竞争者（含信道擦除）。
            hi = mid;
        end
    end
    if hybrid || record_mode
        if isempty(tx_ind)
            feedback = 0;
        elseif isscalar(tx_ind) && trace.channel(l) > epsilon
            feedback = 1;
        else
            feedback = 2;
        end
        if record_mode
            monitor.polling(l) = fixed_rr;
            monitor.feedback(l) = feedback;
        end
        if hybrid
            selector = delta_switch_step(selector, feedback, coll, N);
        end
    end
    state = min(2, state + (trace.arrivals(:, l)' < arrival_rate));
end
