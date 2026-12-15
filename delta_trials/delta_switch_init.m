function s = delta_switch_init(window, rule)
% 选择器仅保存公共反馈的统计量。
assert(window > 0 && window == fix(window));
if nargin < 2
    rule = [2,0]; % 连续两轮；第二项为零表示采用逐轮连续判据。
end
assert(any(numel(rule)==[2,3]) && all(rule==fix(rule)) && rule(1)>=1 && rule(2)>=0);
s.min_frames = 0;
if numel(rule)==3
    assert(rule(3)>=0 && rule(2)==0);
    s.min_frames = rule(3);
end
s.exit_rule = rule;
s.frame_history = zeros(1,rule(1));
s.frames_seen = 0;
s.frame_cursor = 1;
s.polling = false;
s.ring = false(1,window);
s.cursor = 1;
s.filled = 0;
s.idles = 0;
s.frame_slots = 0;
s.frame_idles = 0;
s.streak = 0;
end
