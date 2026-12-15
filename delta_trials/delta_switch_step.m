function s = delta_switch_step(s, feedback, phase_after, N)
% 当前反馈决定下一时隙模式。phase_after 是本时隙处理反馈之后的公开阶段。
if s.polling
    s.frame_slots = s.frame_slots + 1;
    s.frame_idles = s.frame_idles + (feedback == 0);
    if s.frame_slots == N
        if s.frame_idles >= ceil(5*N/8)
            s.streak = s.streak + 1;
        else
            s.streak = 0;
        end
        rounds = s.exit_rule(1);
        if s.exit_rule(2) == 0
            leave = s.streak >= rounds;
            if s.min_frames
                s.frames_seen = min(s.min_frames,s.frames_seen+1);
                leave = leave && s.frames_seen>=s.min_frames;
            end
        else
            % 只在整轮结束时评估，让每个节点贡献相同次数的观测。
            s.frame_history(s.frame_cursor) = s.frame_idles;
            s.frame_cursor = 1 + mod(s.frame_cursor,rounds);
            s.frames_seen = min(rounds,s.frames_seen+1);
            leave = s.frames_seen == rounds && sum(s.frame_history) >= s.exit_rule(2);
        end
        s.frame_slots = 0;
        s.frame_idles = 0;
        if leave
            s = delta_switch_init(numel(s.ring),s.exit_rule);
        end
    end
else
    W = numel(s.ring);
    s.idles = s.idles - s.ring(s.cursor) + (feedback == 0);
    s.ring(s.cursor) = feedback == 0;
    s.cursor = 1 + mod(s.cursor,W);
    s.filled = min(W,s.filled+1);
    if s.filled == W && 4*s.idles < W && phase_after == 0
        s.polling = true;
    end
end
end
