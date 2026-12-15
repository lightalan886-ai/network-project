function tr = switch_trace(seed,N,L)
rng(seed,'twister');
tr.arrivals = rand(N,L);
tr.access = rand(N,L);
tr.channel = rand(1,L);
tr.cold_start = true;
end
