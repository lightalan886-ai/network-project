function check_switch()
folder = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(folder),'delta_medium_access'));
N = 8;
s = delta_switch_init(64);
for t = 1:63
    s = delta_switch_step(s,double(t>16),0,N);
    assert(~s.polling);
end
s = delta_switch_step(s,1,0,N);
assert(s.idles == 16 && ~s.polling);
s = delta_switch_step(s,1,2,N);
assert(s.idles == 15 && ~s.polling);
s = delta_switch_step(s,1,1,N);
assert(~s.polling);
s = delta_switch_step(s,1,0,N);
assert(s.polling);
for idles = [5,4,5,5]
    for k = 1:N
        s = delta_switch_step(s,double(k>idles),0,N);
        if k<N, assert(s.polling); end
    end
    if idles==4, assert(s.streak==0 && s.polling); end
end
assert(~s.polling && s.filled == 0);
% 短暂达标后失效，回到安全阶段时不应执行过期决定。
s = delta_switch_init(64);
for t=1:64, s=delta_switch_step(s,double(t<=49),2,N); end
assert(s.idles==15 && ~s.polling);
s=delta_switch_step(s,0,0,N);
assert(s.idles==16 && ~s.polling);
% 八轮累计规则：未满不退；少一个空闲不退；滑出最旧一轮后恰好达标。
s=delta_switch_init(64,[8,35]);
s.polling=true;
for idles=[3,4,4,4,4,5,5,5]
    for k=1:N, s=delta_switch_step(s,double(k>idles),0,N); end
    assert(s.polling);
end
for k=1:N, s=delta_switch_step(s,double(k>4),0,N); end
assert(~s.polling && s.frames_seen==0 && isequal(s.exit_rule,[8,35]));
% 最短停留对照即使始终空闲，也只能在第 16 轮末生效。
s=delta_switch_init(64,[2,0,16]);
s.polling=true;
for k=1:127, s=delta_switch_step(s,0,0,N); assert(s.polling); end
s=delta_switch_step(s,0,0,N);
assert(~s.polling && s.frames_seen==0);

% 原模拟器在修改前对种子 13 的 psi、theta、attempts 全矩阵的 SHA-256。
L=6000;
tr=switch_trace(13,N,L);
tr.arrival_probability=ones(1,L)*.5/N;
hashes={'dd44ca5f033d81080b2aef910f2ad2efc43341df7127ac9f51f7db46930c199b', ...
        '928c0d6acc94468fd774bf63c715ab1184b29b800734eeae4cd77dcd0f94cab5'};
methods={'random','bisect'};
for k=1:2
    [psi,age,tx]=montecarlo_trial(L,N,ones(1,N)*.5/N,.05,'delta',20,.17,.13,tr,methods{k},true);
    digest=hash('sha256',char(typecast(uint16([psi;age;tx](:)),'uint8')'));
    assert(strcmp(digest,hashes{k}));
end

% 找一个能退出轮询的边界，在最后一个轮询时隙人为制造单包擦除。
L=4000;
tr=switch_trace(25,N,L);
tr.switch_window=64;
tr.arrival_probability=ones(1,L)*.5/N;
args={L,N,ones(1,N)*.5/N,.05,'delta',20,.17,.13};
[~,~,~,~,~,~,m]=montecarlo_trial(args{:},tr,'bisect_switch',true);
ends=find(m.polling(1:end-1) & ~m.polling(2:end));
for t=ends
    if m.feedback(t)==0 && sum(m.feedback(t-N+1:t)==0)>=6, break; end
end
assert(~isempty(ends) && m.feedback(t)==0 && sum(m.feedback(t-N+1:t)==0)>=6);
owner=1+mod(t,N);
tr.arrivals(owner,t-1)=0;
tr.channel(t:t+1)=0;
[p,a,tx,~,~,~,m]=montecarlo_trial(args{:},tr,'bisect_switch',true);
assert(m.polling(t) && ~m.polling(t+1) && tx(t)==1 && m.feedback(t)==2);
assert(a(owner,t)==1 && a(owner,t+1)==2 && p(owner,t)==p(owner,t-1)+1);
fprintf('通过：窗口边界、安全退出、过期决定、连续轮数、旧版全轨迹回归、跨模式保留擦除告警。\n');
end
