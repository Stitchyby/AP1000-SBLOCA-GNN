"""构建并校验统一的6-inch CMT Healthy/F1～F6最终数据集。"""
from __future__ import annotations
import csv, gc, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
LEGACY_ROOT = ROOT.parent / "CMT_FaultDataset_6inch"
sys.path.insert(0, str(LEGACY_ROOT / "scripts"))
from dymola_mat import read_dymola_mat  # noqa: E402

RESULTS, RUNS = ROOT / "results_mat", ROOT / "runs"
CONFIG, DATA, EVENTS, QA = ROOT / "config", ROOT / "data_csv", ROOT / "events", ROOT / "qa"
CASES = ["B000", "B001", "B002", "B003", "B004", "B005", "B006",
         "F1_070", "F1_050", "F1_030", "F1_000",
         "F2_070", "F2_050", "F2_030", "F2_000",
         "F3_150", "F3_200", "F3_300", "F3_500",
         "F4_P02", "F4_P05", "F4_P10", "F4_N02", "F4_N05", "F4_N10",
         "F5_005", "F5_015", "F5_030", "F5_060", "F5_120",
         "F6_005", "F6_010", "F6_020", "F6_040"]
F3_MULTIPLIERS = {"F3_150": 1.5, "F3_200": 2.0, "F3_300": 3.0, "F3_500": 5.0}
B_NUISANCE = {
    "B000": dict(nuisance_parameter="NONE", nuisance_factor=1.0,
                  initial_power_W=3415e6, initial_RCS_pressure_Pa=15513203.909628,
                  CMT_initial_temperature_K=322.15),
    "B001": dict(nuisance_parameter="INITIAL_REACTOR_POWER", nuisance_factor=0.99,
                  initial_power_W=0.99*3415e6, initial_RCS_pressure_Pa=15513203.909628,
                  CMT_initial_temperature_K=322.15),
    "B002": dict(nuisance_parameter="INITIAL_REACTOR_POWER", nuisance_factor=1.01,
                  initial_power_W=1.01*3415e6, initial_RCS_pressure_Pa=15513203.909628,
                  CMT_initial_temperature_K=322.15),
    "B003": dict(nuisance_parameter="INITIAL_RCS_PRESSURE", nuisance_factor=0.998,
                  initial_power_W=3415e6, initial_RCS_pressure_Pa=0.998*15513203.909628,
                  CMT_initial_temperature_K=322.15),
    "B004": dict(nuisance_parameter="INITIAL_RCS_PRESSURE", nuisance_factor=1.002,
                  initial_power_W=3415e6, initial_RCS_pressure_Pa=1.002*15513203.909628,
                  CMT_initial_temperature_K=322.15),
    "B005": dict(nuisance_parameter="CMT_INITIAL_TEMPERATURE", nuisance_factor=-1.0,
                  initial_power_W=3415e6, initial_RCS_pressure_Pa=15513203.909628,
                  CMT_initial_temperature_K=321.15),
    "B006": dict(nuisance_parameter="CMT_INITIAL_TEMPERATURE", nuisance_factor=1.0,
                  initial_power_W=3415e6, initial_RCS_pressure_Pa=15513203.909628,
                  CMT_initial_temperature_K=323.15),
}
VARIABLES = ["CMT_level_true", "CMT_level_measured", "CMT_mass_fraction_true",
    "CMT_mass_fraction_measured", "CMT_ideal_command", "CMT_faulted_command",
    "AOV_A_command", "AOV_A_actual_opening", "AOV_B_command", "AOV_B_actual_opening",
    "CMT_actual_equivalent_opening", "CMT_flow", "CMT_outlet_pressure",
    "CMT_injection_node_pressure", "CMT_pressure_difference", "PZR_pressure",
    "hot_leg_pressure", "cold_leg_pressure", "core_inlet_flow", "core_outlet_temperature",
    "core_power", "break_mass_flow", "S_signal", "ADS1_low_level_signal", "ADS1_signal",
    "ADS123_command", "ADS123_actual_opening", "ADS123_mass_flow", "ADS4_signal",
    "ADS4_command", "ADS4_actual_opening", "ADS4_mass_flow", "ACC_remaining_fraction",
    "ACC_mass_flow", "IRWST_command", "IRWST_actual_opening", "IRWST_mass_flow"]
EVENT_VARS = ["t_trip", "t_S", "t_CMT_command", "t_ADS1_low_level",
              "t_ADS1", "t_ADS2", "t_ADS3", "t_ADS4", "t_IRWST_pressure"]
RAW = {
    "CMT_level_true":"PHS.CMT.level", "CMT_level_measured":"PHS.CMT.level",
    "CMT_mass_fraction_true":"PHS.CMT.liquidVolumeFraction",
    "CMT_mass_fraction_measured":"PHS.CMT_MassFraction.y",
    "CMT_faulted_command":"PHS.CS.CMT_INJ_opening_cmd.y",
    "AOV_A_command":"PHS.CS.CMT_INJ_opening_cmd.y", "AOV_B_command":"PHS.CS.CMT_INJ_opening_cmd.y",
    "AOV_A_actual_opening":"PHS.CMT_OUT_Equivalent.V014_opening_effective",
    "AOV_B_actual_opening":"PHS.CMT_OUT_Equivalent.V015_opening_effective",
    "CMT_flow":"PHS.CMT_OUT_Equivalent.m_flow", "CMT_outlet_pressure":"PHS.CMT_OUT_Equivalent.port_a.p",
    "CMT_injection_node_pressure":"PHS.CMT_OUT_Equivalent.port_b.p",
    "CMT_pressure_difference":"PHS.CMT_OUT_Equivalent.dp", "PZR_pressure":"PHS.pressurizer.drum2Phase.p",
    "hot_leg_pressure":"PHS.hotLeg.port_a.p", "cold_leg_pressure":"PHS.coldlegBroken.port_a.p",
    "core_inlet_flow":"PHS.res_coreInlet.port_a.m_flow", "core_outlet_temperature":"PHS.T_Core_Outlet.T",
    "core_power":"PHS.coreSubchannel.kinetics.Q_total", "break_mass_flow":"PHS.breakmodel1.port_b.m_flow",
    "S_signal":"PHS.CS.S_signal", "ADS1_low_level_signal":"PHS.CS.ADS1_low_level_signal",
    "ADS1_signal":"PHS.CS.ADS1_signal", "ADS4_signal":"PHS.CS.ADS4_signal",
    "ADS123_command":"PHS.CS.ADS123_relief_opening_cmd.y",
    "ADS123_actual_opening":"PHS.ADS123_Valve.opening", "ADS123_mass_flow":"PHS.ADS123_Valve.port_a.m_flow",
    "ADS4_command":"PHS.CS.ADS4_opening_cmd.y", "ADS4_actual_opening":"PHS.ADS4_Valve.opening",
    "ADS4_mass_flow":"PHS.ADS4_Valve.port_a.m_flow", "ACC_remaining_fraction":"PHS.ACC.massFraction",
    "ACC_mass_flow":"PHS.ACC_Valve.m_flow", "IRWST_command":"PHS.CS.IRWST_opening_cmd.y",
    "IRWST_actual_opening":"PHS.IRWST_Valve.opening", "IRWST_mass_flow":"PHS.IRWST_Valve.port_a.m_flow",
    "t_trip":"PHS.CS.t_trip_actual", "t_S":"PHS.CS.t_S_actual",
    "t_ADS1_low_level":"PHS.CS.t_ADS1_low_level", "t_ADS1":"PHS.CS.t_ADS1_actual",
    "t_ADS4":"PHS.CS.t_ADS4_actual", "t_IRWST_pressure":"PHS.CS.t_IRWST_pressure_actual"}

def exact(values):
    valid=values[np.isfinite(values)&(values<1e30)]
    return float(valid[-1]) if valid.size else np.nan
def first_time(time, values, threshold):
    hits=np.flatnonzero(values>threshold); return float(time[hits[0]]) if hits.size else np.nan
def make_accessor(names,time,series):
    cache={}
    def get(name):
        if name in cache: return cache[name]
        if name in names: value=series(name)
        elif name=="CMT_ideal_command":
            t_s=exact(get("t_S")); value=np.clip(time-t_s-2.0,0,1) if np.isfinite(t_s) else np.zeros_like(time)
        elif name=="CMT_actual_equivalent_opening": value=.5*(get("AOV_A_actual_opening")+get("AOV_B_actual_opening"))
        elif name=="t_CMT_command": value=np.full_like(time,exact(get("t_S"))+2.0)
        elif name in ("t_ADS2","t_ADS3"):
            t_ads1=exact(get("t_ADS1")); delay=148.0 if name=="t_ADS2" else 168.0
            value=np.full_like(time,t_ads1+delay if np.isfinite(t_ads1) else 1e99)
        else:
            raw=RAW[name]
            if raw not in names: raise KeyError(f"{name}缺少原始变量{raw}")
            value=series(raw)
        cache[name]=value; return value
    return get
def write_dicts(path,rows):
    with path.open("w",newline="",encoding="utf-8-sig") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)

def main():
    for folder in (CONFIG,DATA,EVENTS,QA): folder.mkdir(parents=True,exist_ok=True)
    with (LEGACY_ROOT/"config"/"cases_phase1.csv").open(encoding="utf-8-sig",newline="") as stream:
        old_rows={row["case_id"]:row for row in csv.DictReader(stream)}
    config_rows=[]; validation=[]; physics=[]; event_summary=[]; manifest=[]
    for case_id in CASES:
        if case_id in B_NUISANCE:
            case=dict(old_rows["B000"])
            case["case_id"] = case_id
            case.update(B_NUISANCE[case_id])
            case.update(
                fault_class="NORMAL",
                fault_mode="0",
                fault_component="NONE",
                fault_severity="0",
                AOV_A_opening="1",
                AOV_B_opening="1",
                R_multiplier="1",
                sensor_bias="0",
                extra_command_delay="0",
                actuator_open_time="1",
                expected_propagation_path=(
                    "HEALTHY_CMT_UNDER_6INCH_SBLOCA: no injected CMT fault; "
                    f"nuisance={B_NUISANCE[case_id]['nuisance_parameter']}"),
            )
        else:
            case=dict(old_rows[case_id])
            case.update(nuisance_parameter="NONE", nuisance_factor=1.0,
                initial_power_W=3415e6, initial_RCS_pressure_Pa=15513203.909628,
                CMT_initial_temperature_K=322.15)
        if case_id in F3_MULTIPLIERS:
            k=F3_MULTIPLIERS[case_id]
            case.update(fault_class="CMT_DOWNSTREAM_COMMON_PATH_DEGRADATION",
                fault_component="CMT_POST_ISOLATION_COMMON_INJECTION_PATH",fault_severity=str(k),R_multiplier=str(k),
                expected_propagation_path="阀后公共路径阻力增大→CMT流量下降→排空变慢→ADS/ACC/IRWST时序变化")
        case.update(model_version="AP1000_SmallBreak_LOCA_Final_6inch_unified_20260825",
            result_file=str((RESULTS/f"{case_id}.mat").resolve()),
            simulation_date="2026-08-27" if case_id in B_NUISANCE and case_id != "B000" else "2026-08-25")
        if case_id in B_NUISANCE and case_id != "B000":
            case["git_commit"] = "fc65c4b2c16e84ce3cf6d75ade41c1b2dad49877+worktree"
        names,time,series=read_dymola_mat(RESULTS/f"{case_id}.mat"); get=make_accessor(names,time,series); reasons=[]
        log=RUNS/case_id/"run.log"
        if not log.exists() or "success=true" not in log.read_text(errors="replace"): reasons.append("run.log未记录success=true")
        if time[-1]<2399.9: reasons.append(f"仿真仅到{time[-1]:.3f}s")
        try:
            for variable in VARIABLES+EVENT_VARS: get(variable)
        except KeyError as exc: reasons.append(str(exc))
        a,b=get("AOV_A_actual_opening"),get("AOV_B_actual_opening")
        true_frac,measured_frac=get("CMT_mass_fraction_true"),get("CMT_mass_fraction_measured"); mode=int(case["fault_mode"])
        if abs(float(np.max(a))-float(case["AOV_A_opening"]))>2e-3: reasons.append("V014最大开度不符")
        if abs(float(np.max(b))-float(case["AOV_B_opening"]))>2e-3: reasons.append("V015最大开度不符")
        if mode==4 and float(np.max(np.abs(measured_frac-np.clip(true_frac+float(case["sensor_bias"]),0,1))))>2e-6: reasons.append("F4传感器方程不符")
        t_s,t_command=exact(get("t_S")),exact(get("t_CMT_command"))
        if mode==5 and abs((t_command-t_s)-(2+float(case["extra_command_delay"])))>1e-3: reasons.append("F5指令延迟不符")
        if mode==6 and abs((first_time(time,a,.999)-t_command)-float(case["actuator_open_time"]))>1.0: reasons.append("F6全开时间不符")
        if case_id in B_NUISANCE:
            healthy_expected={
                "CMT_fault_mode": 0.0,
                "AOV_A_fault_opening": 1.0,
                "AOV_B_fault_opening": 1.0,
                "CMT_level_sensor_bias": 0.0,
                "extra_CMT_delay": 0.0,
                "CMT_fault_open_time": 1.0,
                "PHS.CMT_OUT_Equivalent.downstreamResistanceMultiplier": 1.0,
            }
            for name, expected in healthy_expected.items():
                if name not in names or not np.isclose(float(series(name)[-1]), expected, atol=1e-7):
                    reasons.append(f"Healthy参数{name}不符")
            q_expected=float(case["initial_power_W"]); p_expected=float(case["initial_RCS_pressure_Pa"])
            t_expected=float(case["CMT_initial_temperature_K"])
            for name, expected in {
                "PHS.data.Q_total_th":q_expected, "PHS.CS.data.Q_total_th":q_expected,
                "PHS.data.p_nominal":p_expected, "PHS.CS.data.p_nominal":p_expected,
                "PHS.data.T_CMT_start":t_expected}.items():
                if name not in names or not np.isclose(float(series(name)[-1]), expected, rtol=1e-7, atol=1e-3):
                    reasons.append(f"Healthy扰动参数{name}不符")
        if case_id in F3_MULTIPLIERS:
            rname="PHS.CMT_OUT_Equivalent.downstreamResistanceMultiplier"
            if rname in names and abs(float(series(rname)[-1])-F3_MULTIPLIERS[case_id])>1e-6: reasons.append("F3阻力倍率不符")
        t_ads4=exact(get("t_ADS4")); post_ads4=np.nan
        if np.isfinite(t_ads4) and t_ads4+60<time[-1]:
            post_ads4=float(np.min(get("CMT_faulted_command")[time>=t_ads4+60]))
            if post_ads4<.999: reasons.append("ADS4后CMT被固定关闭")
        t_irwst_pressure=exact(get("t_IRWST_pressure")); t_irwst_flow=first_time(time,np.abs(get("IRWST_mass_flow")),1.0)
        status="PASSED" if not reasons else "FAILED"; case["simulation_status"]=status; config_rows.append(case)
        validation.append(dict(case_id=case_id,status=status,stop_time_s=float(time[-1]),max_AOV_A=float(np.max(a)),
            max_AOV_B=float(np.max(b)),post_ADS4_CMT_command_min=post_ads4,reasons=" | ".join(reasons)))
        physics.append(dict(case_id=case_id,fault_mode=mode,peak_CMT_flow_kg_s=float(np.max(get("CMT_flow"))),
            cumulative_CMT_kg=float(np.trapezoid(np.maximum(get("CMT_flow"),0),time)),CMT_fraction_2400=float(true_frac[-1]),
            PZR_pressure_2400_MPa=float(get("PZR_pressure")[-1]/1e6),t_S_s=t_s,t_ADS1_s=exact(get("t_ADS1")),
            t_ADS4_s=t_ads4,t_IRWST_pressure_s=t_irwst_pressure,t_IRWST_flow_s=t_irwst_flow))
        events={"case_id":case_id,**{name:exact(get(name)) for name in EVENT_VARS},
            "t_CMT_flow_start":first_time(time,np.abs(get("CMT_flow")),1.0),
            "t_ACC_start":first_time(time,np.abs(get("ACC_mass_flow")),1.0),"t_IRWST_flow_start":t_irwst_flow}
        event_summary.append(events); grid=np.arange(0,2400.0001,.5)
        labels=["case_id","fault_mode","fault_class","fault_component","fault_severity","expected_propagation_path"]
        csv_path=DATA/f"{case_id}.csv"
        # B000 is the previously accepted baseline. Preserve its original export
        # when extending the family with B001-B006; only create it if absent.
        if case_id!="B000" or not csv_path.exists():
            with csv_path.open("w",newline="",encoding="utf-8-sig") as stream:
                writer=csv.writer(stream); writer.writerow(["time"]+VARIABLES+labels); interp={name:np.interp(grid,time,get(name)) for name in VARIABLES}
                for i,stamp in enumerate(grid): writer.writerow([stamp]+[interp[name][i] for name in VARIABLES]+[case[name] for name in labels])
        with (EVENTS/f"{case_id}_events.csv").open("w",newline="",encoding="utf-8-sig") as stream:
            writer=csv.writer(stream); writer.writerow(["event","time_s"]); writer.writerows((k,v) for k,v in events.items() if k!="case_id")
        manifest.append(dict(case_id=case_id,fault_group="B" if case_id.startswith("B") else case_id.split("_")[0],
            result_file=str((RESULTS/f"{case_id}.mat").resolve()),csv_file=str((DATA/f"{case_id}.csv").resolve()),status=status))
        print(case_id,status,f"stop={time[-1]:.1f}"); del names,time,series,get,a,b,true_frac,measured_frac; gc.collect()
    write_dicts(CONFIG/"cases_final.csv",config_rows); write_dicts(CONFIG/"dataset_manifest.csv",manifest)
    write_dicts(QA/"validation_summary.csv",validation); write_dicts(QA/"physics_summary.csv",physics); write_dicts(QA/"event_summary.csv",event_summary)
    failures=[row for row in validation if row["status"]!="PASSED"]
    print(f"passed={len(validation)-len(failures)} failed={len(failures)}"); raise SystemExit(1 if failures else 0)
if __name__=="__main__": main()
