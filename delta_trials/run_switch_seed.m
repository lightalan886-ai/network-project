function run_switch_seed(seed, config_path, output_dir, suite)
% 每个场景写一个临时二进制文件，以便 Python 按种子核对和汇总。
folder = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(folder),'delta_medium_access'));
cfg = jsondecode(fileread(config_path));
N = cfg.nodes;
L = cfg.warmup + cfg.observe;
tr = switch_trace(seed,N,L);
tr.switch_window = cfg.window;
names = fieldnames(cfg.scenarios);
if strcmp(suite,'dev'), names = {'main'}; end
for j = 1:numel(names)
    name = names{j};
    sections = cfg.scenarios.(name);
    if isvector(sections), sections = reshape(sections,1,3); end
    rho = ones(1,L) * sections(1,3);
    for i = 1:rows(sections)
        rho(cfg.warmup + (sections(i,1):sections(i,2))) = sections(i,3);
    end
    tr.arrival_probability = rho/N;
    path = fullfile(output_dir,sprintf('%s_%d.bin',name,seed));
    fid = fopen([path '.part'],'wb','ieee-le');
    assert(fid >= 0);
    cleaner = onCleanup(@() fclose(fid));
    for k = 1:numel(cfg.methods)
        method = cfg.methods{k};
        if isfield(cfg,'exit_rules') && isfield(cfg.exit_rules,method)
            tr.exit_rule = cfg.exit_rules.(method);
            method = 'bisect_switch';
        end
        protocol = 'delta';
        if any(strcmp(method,{'round_robin','alarm_rr'})), protocol = method; end
        [~,age,tx,~,~,cr,mon] = montecarlo_trial(L,N,ones(1,N)*cfg.model_load/N, ...
            cfg.epsilon,protocol,cfg.K,.17,.13,tr,method,true);
        if strcmp(method,'round_robin'), fixed_age = age; end
        if strcmp(method,'alarm_rr'), assert(isequal(age,fixed_age)); end
        data = [age; tx; mon.feedback; mon.polling; cr.phase_after];
        assert(all(data(:)>=0) && max(data(:)) <= intmax('uint16'));
        assert(fwrite(fid,data,'uint16') == numel(data));
    end
    clear cleaner
    [ok,msg] = movefile([path '.part'],path,'f');
    assert(ok,msg);
end
end
