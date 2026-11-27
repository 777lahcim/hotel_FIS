% run_fis.m - demo w MATLAB (Fuzzy Logic Toolbox); wymaga pliku hotel_cancel_risk.fis
fis = readfis('hotel_cancel_risk.fis');
scen = [3 0 2; 120 0 0; 300 0 0; 200 1 0; 14 3 0; 250 0 3; 365 5 0; 60 0 0];
risk = evalfis(fis, scen);
disp(table(scen(:,1), scen(:,2), scen(:,3), round(risk,1), 'VariableNames', {'lead_time','prev_cancel','special_req','risk_pct'}));
figure; gensurf(fis, [1 2]); title('cancel\_risk(lead\_time, previous\_cancellations)');
figure; gensurf(fis, [1 3]); title('cancel\_risk(lead\_time, special\_requests)');
% fuzzyLogicDesigner(fis)   % edytor graficzny
% ruleview(fis)             % podglad aktywacji regul
