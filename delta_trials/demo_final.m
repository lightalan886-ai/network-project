function demo_final(seed)
% 现场运行一个种子，展示同一条轨迹在两种负载下的四种接入策略。
if nargin == 0, seed = 13; end
out = [tempname() '.csv'];
cleanup = onCleanup(@() delete(out));
run_trials(8, seed, 6000, [0.5 0.8], 0.05, 20, out);
fid = fopen(out, 'r');
close_file = onCleanup(@() fclose(fid));
data = textscan(fid, '%f%f%f%s%f%f%f%f%f%f%f%f%f%f', 'Delimiter', ',', 'HeaderLines', 1);
clear close_file;
fprintf('\nN=8, seed=%d, erasure=5%%, 5000 observed slots\n', seed);
fprintf('load  method         AoII>5(%%)   mean AoII   attempts/slot\n');
for j = 1:numel(data{1})
    fprintf('%.1f   %-12s  %8.3f   %9.3f   %10.3f\n', ...
        data{2}(j), data{4}{j}, 100*data{6}(j), data{5}(j), data{9}(j));
end
end
