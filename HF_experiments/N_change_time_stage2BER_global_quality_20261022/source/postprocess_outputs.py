"""Create comparison tables and diagnostic figures from completed both-term runs."""

from pathlib import Path
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
HF = Path(r"D:\TRANSFORM_Codex\HF")
SUCCESS = {"OK_INTERNAL_FLASH", "OK_OUTLET_FLASH_FALLBACK", "OK_SINGLE_PHASE_NO_FLASH_FALLBACK"}
FACILITIES = ("L3-1", "Marviken", "Park", "Sozzi Nozzle 2 (screened Fig. 5)", "Sozzi Nozzle 3")


def main():
    points = pd.read_csv(OUT / "Stage2BER_both_terms_all_points_666.csv", low_memory=False)
    metrics = pd.read_csv(OUT / "Stage2BER_both_terms_metrics.csv")
    selection = pd.read_csv(OUT / "Stage2BER_both_terms_training_selection.csv")
    selected = dict(zip(selection.loc[selection.selected,"model"], selection.loc[selection.selected,"tau_star_ms"]))

    equal = []
    for model, tau in selected.items():
        g = metrics[(metrics.model.eq(model)) & metrics.tau_star_ms.eq(tau) & metrics.scope.isin(FACILITIES)]
        equal.append({"model":model,"tau_star_ms":tau,"facility_count":len(g),
                      "facility_equal_weight_MAPE_pct":g.MAPE_pct.mean(),
                      "facility_equal_weight_abs_Bias_pct":g.Bias_pct.abs().mean(),
                      "minimum_facility_success_rate_pct":g.success_rate_applicable_pct.min()})
    pd.DataFrame(equal).to_csv(OUT / "Stage2BER_both_terms_facility_equal_weight.csv",index=False,encoding="utf-8-sig")

    common_rows=[]
    training_keys=set(pd.read_csv(ROOT/"data"/"l31_training21_keys.csv").point_key)
    scope_masks={f:(lambda d,f=f:d.facility.eq(f)) for f in FACILITIES}
    scope_masks["L3-1 training 21"]=lambda d:d.facility.eq("L3-1")&d.point_key.isin(training_keys)
    scope_masks["L3-1 later redigitized 30"]=lambda d:d.facility.eq("L3-1")
    for model,tau in selected.items():
        dm=points[points.model.eq(model)]
        for scope,mask_fn in scope_masks.items():
            ds=dm[mask_fn(dm)]
            counts=ds[ds.status.isin(SUCCESS)].groupby("point_key").size()
            keys=set(counts[counts.eq(2)].index)
            for t,g in ds[ds.point_key.isin(keys)].groupby("tau_star_ms"):
                err=g.relative_error_pct.dropna()
                common_rows.append({"model":model,"scope":scope,"tau_star_ms":t,"common_sample_n":len(keys),
                                    "MAPE_pct":err.abs().mean(),"Bias_pct":err.mean(),
                                    "success_rate_pct":100.0*len(err)/max(1,len(keys))})
    pd.DataFrame(common_rows).to_csv(OUT/"Stage2BER_both_terms_fixed_common_sample_metrics.csv",index=False,encoding="utf-8-sig")

    branch=[]
    for (model,tau,facility),g in points.groupby(["model","tau_star_ms","facility"]):
        branch.append({"model":model,"tau_star_ms":tau,"facility":facility,"n":len(g),
                       "not_applicable":int((~g.input_applicable.eq(True)).sum()),
                       "internal_flash":int(g.status.eq("OK_INTERNAL_FLASH").sum()),
                       "outlet_flash_fallback":int(g.status.eq("OK_OUTLET_FLASH_FALLBACK").sum()),
                       "single_phase_fallback":int(g.status.eq("OK_SINGLE_PHASE_NO_FLASH_FALLBACK").sum()),
                       "failed":int((g.input_applicable.eq(True)&~g.status.isin(SUCCESS)).sum())})
    pd.DataFrame(branch).to_csv(OUT / "Stage2BER_both_terms_branch_summary.csv",index=False,encoding="utf-8-sig")

    terms=[]
    for model,tau in selected.items():
        d=points[(points.model.eq(model))&points.tau_star_ms.eq(tau)&points.status.eq("OK_INTERNAL_FLASH")]
        for facility,g in d.groupby("facility"):
            terms.append({"model":model,"tau_star_ms":tau,"facility":facility,"n_internal":len(g),
                          "Phi_median":(g.Phi_E if model=="2B-E" else g.Phi_R).median(),
                          "first_term_scale_median":(g.critical_term_first_modified/g.critical_term_first_original).median(),
                          "second_term_scale_median":(g.critical_term_second_modified/g.critical_term_second_original).median(),
                          "first_share_modified_median":g.critical_share_first_modified.median(),
                          "second_share_modified_median":g.critical_share_second_modified.median()})
    pd.DataFrame(terms).to_csv(OUT / "Stage2BER_both_terms_critical_terms_summary.csv",index=False,encoding="utf-8-sig")

    pressure=[]
    for model,tau in selected.items():
        dm=points[points.model.eq(model)]
        base=dm[dm.tau_star_ms.eq(0) & dm.status.eq("OK_INTERNAL_FLASH")]
        cand=dm[dm.tau_star_ms.eq(tau) & dm.status.eq("OK_INTERNAL_FLASH")]
        paired=base.merge(cand,on="point_key",suffixes=("_base","_candidate"))
        for facility,g in paired.groupby("facility_base"):
            pressure.append({
                "model":model,"tau_star_ms":tau,"facility":facility,"n_common_internal":len(g),
                "x_exit_ratio_median":(g.x_c_candidate/g.x_c_base).median(),
                "two_phase_friction_ratio_median":(g.dp_f_tp_candidate/g.dp_f_tp_base).median(),
                "acceleration_dp_ratio_median":(g.dp_acc_candidate/g.dp_acc_base).median(),
                "total_dp_ratio_median":(g.dp_total_candidate/g.dp_total_base).median(),
                "G_ratio_median":(g.G_candidate/g.G_base).median(),
            })
    pd.DataFrame(pressure).to_csv(
        OUT / "Stage2BER_global_quality_pressure_loss_summary.csv",index=False,encoding="utf-8-sig"
    )

    old_paths={
        "2B-E": HF/"N_change_time_stage2BE_exp_derivative"/"outputs"/"Stage2BE_metrics.csv",
        "2B-R_p2": HF/"N_change_time_stage2BR_p2_derivative"/"outputs"/"Stage2BR_p2_metrics.csv",
    }
    old_tau={"2B-E":5.0,"2B-R_p2":2.0}
    compare=[]
    scopes=("L3-1 training 21","L3-1 later redigitized 30","Marviken","Park","Sozzi Nozzle 2 (screened Fig. 5)","Sozzi Nozzle 3")
    for model,tau in selected.items():
        old=pd.read_csv(old_paths[model])
        for scope in scopes:
            old_row=old[(old.scope.eq(scope))&old.tau_star_ms.eq(old_tau[model])].iloc[0]
            new_row=metrics[(metrics.model.eq(model))&metrics.scope.eq(scope)&metrics.tau_star_ms.eq(tau)].iloc[0]
            compare.append({"model":model,"scope":scope,"derivative_only_tau_star_ms":old_tau[model],
                            "derivative_only_MAPE_pct":old_row.MAPE_pct,"both_terms_tau_star_ms":tau,
                            "both_terms_MAPE_pct":new_row.MAPE_pct,
                            "both_minus_derivative_only_MAPE_pp":new_row.MAPE_pct-old_row.MAPE_pct})
    pd.DataFrame(compare).to_csv(OUT/"Stage2BER_both_vs_derivative_only.csv",index=False,encoding="utf-8-sig")

    fig,axes=plt.subplots(1,2,figsize=(11,4.3),sharey=True)
    for ax,(model,tau) in zip(axes,selected.items()):
        d=points[(points.model.eq(model))&points.tau_star_ms.eq(tau)&points.status.eq("OK_INTERNAL_FLASH")].copy()
        d["Phi"]=d.Phi_E if model=="2B-E" else d.Phi_R
        for facility,g in d.groupby("facility"):
            ax.hist(g.Phi,bins=np.linspace(0,1,21),histtype="step",linewidth=1.4,label=facility)
        ax.set(title=f"{model}, tau*={tau:g} ms",xlabel="Phi",ylabel="count"); ax.grid(alpha=.2)
    axes[1].legend(fontsize=7); fig.tight_layout(); fig.savefig(OUT/"03_candidate_Phi_distribution.png",dpi=180); plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(11,4.3),sharey=True)
    for ax,(model,tau) in zip(axes,selected.items()):
        d=points[(points.model.eq(model))&points.tau_star_ms.eq(tau)&points.status.isin(SUCCESS)]
        for facility,g in d.groupby("facility"):
            ax.scatter(1000*g.tau_res_s,g.G_new_over_SEG,s=11,alpha=.65,label=facility)
        ax.axhline(1,color="black",lw=.8); ax.set(title=f"{model}, tau*={tau:g} ms",xlabel="residence time (ms)",ylabel="G_new/G_SEG"); ax.grid(alpha=.2)
    axes[1].legend(fontsize=7); fig.tight_layout(); fig.savefig(OUT/"04_G_ratio_vs_residence_time.png",dpi=180); plt.close(fig)

    overlap=[]
    fig,axes=plt.subplots(1,2,figsize=(11,4.3),sharey=True)
    for ax,(model,tau) in zip(axes,selected.items()):
        d=points[(points.model.eq(model))&points.tau_star_ms.eq(tau)&points.status.isin(SUCCESS)]
        l3=d[d.facility.eq("L3-1")&d.point_key.isin(set(pd.read_csv(ROOT/"data"/"l31_training21_keys.csv").point_key))]
        lo,hi=l3.tau_res_s.min(),l3.tau_res_s.max()
        soz=d[d.facility.eq("Sozzi Nozzle 2 (screened Fig. 5)")].copy()
        soz["in_L31_training_tau_range"]=soz.tau_res_s.between(lo,hi)
        soz["L31_training_tau_min_s"]=lo; soz["L31_training_tau_max_s"]=hi; overlap.append(soz)
        ax.scatter(1000*l3.tau_res_s,l3.relative_error_pct,label="L3 Training21",s=24)
        ax.scatter(1000*soz.tau_res_s,soz.relative_error_pct,label="Sozzi N2",s=16,alpha=.65)
        ax.axvspan(1000*lo,1000*hi,color="grey",alpha=.12); ax.axhline(0,color="black",lw=.8)
        ax.set(title=model,xlabel="residence time (ms)",ylabel="relative error (%)"); ax.grid(alpha=.2)
    pd.concat(overlap,ignore_index=True).to_csv(OUT/"Stage2BER_both_terms_Sozzi_overlap_points.csv",index=False,encoding="utf-8-sig")
    axes[1].legend(fontsize=8); fig.tight_layout(); fig.savefig(OUT/"05_Sozzi_L31_residence_overlap.png",dpi=180); plt.close(fig)


if __name__ == "__main__":
    main()
