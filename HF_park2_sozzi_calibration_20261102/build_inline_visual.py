"""Build the inline D3 fragment from the completed training-only scan."""

from __future__ import annotations

import json
from pathlib import Path
import re

import pandas as pd


ROOT = Path(r"C:\Users\Yangxiaobing\.codex\visualizations\2026\11\02\01a19b83-c020-7ec1-92c8-6099699c7940")
SOURCE = Path(__file__).resolve().parent / "outputs" / "joint_mape_bias_grid_training_only.csv"
TARGET = ROOT / "park-sozzi-mape-bias.html"


def main() -> None:
    df = pd.read_csv(SOURCE)
    cols = ["p", "tau_star_ms", "equal_group_MAPE_pct", "mean_abs_group_Bias_pct"]
    records = df[cols].rename(columns={
        "tau_star_ms": "tau", "equal_group_MAPE_pct": "mape", "mean_abs_group_Bias_pct": "bias"
    }).to_dict(orient="records")
    data_json = json.dumps(records, separators=(",", ":"))
    holdout = []
    for p in (2, 3, 4, 5):
        predictions = Path(__file__).resolve().parent / "outputs" / (
            f"p{p}_best_l3_1_predictions.csv" if p in (2, 3)
            else f"p{p}_training_optimum_l3_1_predictions.csv"
        )
        frame = pd.read_csv(predictions)
        for i, row in frame.iterrows():
            match = re.search(r"t([0-9.]+)s$", str(row["run_id"]))
            holdout.append({"p": p, "time": float(match.group(1)) if match else float(i),
                            "error": float(row["error_pct"]), "run_id": str(row["run_id"])})
    holdout_json = json.dumps(holdout, separators=(",", ":"))
    fragment = r'''<div id="park-sozzi-mape-bias">
  <h2>Park–Sozzi 标定：MAPE 与组间 Bias</h2>
  <p class="text-small text-muted">参数选择仅使用两个 Park 短管组和 Sozzi L/D=8.5；p=1 按结构假设排除。L3-1 误差单独作为外推核查，不进入参数选择。</p>
  <div class="viz-row"><label class="form-label" for="bias-weight">Bias 权重 λ：<output id="bias-weight-value">1.0</output></label><input class="form-range" id="bias-weight" type="range" min="0" max="5" step="0.1" value="1"></div>
  <div id="selection" aria-live="polite"></div>
  <div class="charts"><svg id="lambda-chart" role="img" aria-label="Bias 权重敏感性下各 p 的重优化目标曲线"></svg><svg id="pareto-chart" role="img" aria-label="当前权重下各 p 和 τ* 的 MAPE 与组间绝对 Bias Pareto 图"></svg><div class="holdout-wrap"><svg id="holdout-chart" role="img" aria-label="L3-1 外推的逐工况相对预测误差曲线"></svg><div id="holdout-legend" class="viz-row" aria-label="误差曲线图例"></div><p class="text-small text-muted">横轴为 L3-1 实验时间；纵轴为相对预测误差：(预测值/实验值 − 1) × 100%。负值表示低估，正值表示高估。各曲线的 τ* 是对应 p 在 Park + Sozzi 标定集上的无约束最优值。</p></div></div>
  <style>#park-sozzi-mape-bias .charts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem}#park-sozzi-mape-bias .holdout-wrap{grid-column:1/-1}@media(max-width:600px){#park-sozzi-mape-bias .charts{grid-template-columns:minmax(0,1fr)}#park-sozzi-mape-bias .holdout-wrap{grid-column:auto}}</style>
  <script src="https://cdn.jsdelivr.net/npm/d3@7.9.0/dist/d3.min.js"></script>
  <script>
    (() => {
      const root = document.getElementById("park-sozzi-mape-bias");
      const data = __DATA__;
      const holdout = __HOLDOUT__;
      const colors = new Map([[2,"var(--viz-series-1)"],[3,"var(--viz-series-2)"],[4,"var(--viz-series-3)"],[5,"var(--viz-series-4)"]]);
      const tauByP = new Map([[2,2.078133],[3,2.0],[4,1.827518],[5,1.818685]]);
      const lambdaSvg=d3.select(root.querySelector("#lambda-chart")), paretoSvg=d3.select(root.querySelector("#pareto-chart")), holdoutSvg=d3.select(root.querySelector("#holdout-chart"));
      const slider=root.querySelector("#bias-weight"), valueLabel=root.querySelector("#bias-weight-value"), selection=root.querySelector("#selection");
      root.querySelector("#holdout-legend").innerHTML=[2,3,4,5].map(p=>`<span style="color:${colors.get(p)}">● p=${p}, τ*=${tauByP.get(p).toFixed(3)} ms</span>`).join("　");
      const taus=[...new Set(data.map(d=>d.tau))].sort((a,b)=>a-b);
      function plot(svg,title,xLabel,yLabel,xDomain,yDomain){
        const width=Math.max(320,svg.node().parentElement.clientWidth), height=width<500?340:390, m={top:42,right:18,bottom:58,left:66};
        svg.attr("viewBox",`0 0 ${width} ${height}`).attr("height",height).selectAll("*").remove();
        svg.append("text").attr("x",m.left).attr("y",22).attr("fill","var(--foreground)").attr("font-size",14).text(title);
        const x=d3.scaleLinear(xDomain,[m.left,width-m.right]), y=d3.scaleLinear(yDomain,[height-m.bottom,m.top]);
        const gx=svg.append("g").attr("transform",`translate(0,${height-m.bottom})`).call(d3.axisBottom(x).ticks(5));
        const gy=svg.append("g").attr("transform",`translate(${m.left},0)`).call(d3.axisLeft(y).ticks(5));
        gx.selectAll("text").attr("fill","var(--muted-foreground)");gy.selectAll("text").attr("fill","var(--muted-foreground)");
        gx.selectAll("path,line").attr("stroke","var(--border)");gy.selectAll("path,line").attr("stroke","var(--border)");
        svg.append("text").attr("class","axis-title").attr("data-axis","x").attr("x",(m.left+width-m.right)/2).attr("y",height-10).attr("text-anchor","middle").attr("fill","var(--foreground)").attr("font-size",12).text(xLabel);
        svg.append("text").attr("class","axis-title").attr("data-axis","y").attr("transform","rotate(-90)").attr("x",-(m.top+height-m.bottom)/2).attr("y",16).attr("text-anchor","middle").attr("fill","var(--foreground)").attr("font-size",12).text(yLabel);
        return {x,y,width,height,m};
      }
      function render(){
        const lambda=Number(slider.value);valueLabel.value=lambda.toFixed(1);valueLabel.textContent=lambda.toFixed(1);
        const scored=data.map(d=>({...d,J:d.mape+lambda*d.bias}));
        const optima=[2,3,4,5].map(p=>scored.filter(d=>d.p===p).reduce((a,b)=>a.J<=b.J?a:b));
        const overall=optima.reduce((a,b)=>a.J<=b.J?a:b);
        selection.textContent=`当前选择：p=${overall.p}, τ*=${overall.tau.toFixed(2)} ms；MAPE=${overall.mape.toFixed(3)}%，平均 |组 Bias|=${overall.bias.toFixed(3)}%，J=${overall.J.toFixed(3)}%。`;
        const curveData=[0,0.1,0.2,0.3,0.4,0.5,0.75,1,1.25,1.5,2,3,4,5].map(l=>({lambda:l, ...Object.fromEntries([2,3,4,5].map(p=>{const best=data.filter(d=>d.p===p).reduce((a,b)=>(a.mape+l*a.bias)<=(b.mape+l*b.bias)?a:b);return [`p${p}`,best.mape+l*best.bias]}))}));
        const yvals=curveData.flatMap(d=>[d.p2,d.p3,d.p4,d.p5]), ymin=d3.min(yvals), ymax=d3.max(yvals);
        const c=plot(lambdaSvg,"每个 λ 下重新优化 τ*","Bias 权重 λ","最小联合目标 J (%)",[0,5],[ymin-(ymax-ymin)*.06,ymax+(ymax-ymin)*.06]);
        const line=d3.line().x(d=>c.x(d.lambda)).y(d=>c.y(d.value));
        for(const p of [2,3,4,5]){const vals=curveData.map(d=>({lambda:d.lambda,value:d[`p${p}`]}));lambdaSvg.append("path").datum(vals).attr("fill","none").attr("stroke",colors.get(p)).attr("stroke-width",p===overall.p?2.7:1.7).attr("d",line);}
        lambdaSvg.selectAll("text.series-label").data([2,3,4,5]).join("text").attr("class","series-label").attr("x",c.width-48).attr("y",(p,i)=>c.m.top+16*i).attr("fill",p=>colors.get(p)).attr("font-size",12).text(p=>`p=${p}`);
        const current=optima;
        const xDomain=d3.extent(current,d=>d.mape), yDomain=d3.extent(current,d=>d.bias);
        const padX=(xDomain[1]-xDomain[0])*.07||.1,padY=(yDomain[1]-yDomain[0])*.07||.1;
        const q=plot(paretoSvg,"当前 λ 的 MAPE–Bias 权衡","等权 MAPE (%)","平均 |组 Bias| (%)",[xDomain[0]-padX,xDomain[1]+padX],[yDomain[0]-padY,yDomain[1]+padY]);
        for(const p of [2,3,4,5]){
          const d=current.find(v=>v.p===p);
          paretoSvg.append("circle").attr("cx",q.x(d.mape)).attr("cy",q.y(d.bias)).attr("r",p===overall.p?7:5).attr("fill",colors.get(p)).attr("data-tooltip",`p=${p}; τ*=${d.tau.toFixed(2)} ms; MAPE=${d.mape.toFixed(3)}%; mean |group Bias|=${d.bias.toFixed(3)}%`).attr("aria-label",`p ${p}, tau ${d.tau.toFixed(2)} milliseconds, MAPE ${d.mape.toFixed(3)} percent, mean absolute group Bias ${d.bias.toFixed(3)} percent`);
          paretoSvg.append("text").attr("x",q.x(d.mape)+8).attr("y",q.y(d.bias)-7).attr("fill","var(--foreground)").attr("font-size",12).text(`p=${p}`);
        }
        const errorExtent=d3.extent(holdout,d=>d.error), errorPad=(errorExtent[1]-errorExtent[0])*.08;
        const h=plot(holdoutSvg,"L3-1 逐工况外推误差（未参与选参）","Experiment time, t (s)","Relative error (%)",d3.extent(holdout,d=>d.time),[errorExtent[0]-errorPad,errorExtent[1]+errorPad]);
        holdoutSvg.append("line").attr("x1",h.x(d3.min(holdout,d=>d.time))).attr("x2",h.x(d3.max(holdout,d=>d.time))).attr("y1",h.y(0)).attr("y2",h.y(0)).attr("stroke","var(--border)").attr("stroke-dasharray","4 4");
        for(const p of [2,3,4,5]){
          const points=holdout.filter(d=>d.p===p).sort((a,b)=>a.time-b.time);
          const path=d3.line().x(d=>h.x(d.time)).y(d=>h.y(d.error));
          holdoutSvg.append("path").datum(points).attr("fill","none").attr("stroke",colors.get(p)).attr("stroke-width",p===overall.p?2.5:1.6).attr("d",path);
          holdoutSvg.selectAll(`circle.err-p${p}`).data(points).join("circle").attr("class",`err-p${p}`).attr("cx",d=>h.x(d.time)).attr("cy",d=>h.y(d.error)).attr("r",3).attr("fill",colors.get(p)).attr("data-tooltip",d=>`${d.run_id}; p=${p}; relative error=${d.error.toFixed(2)}%`).attr("aria-label",d=>`${d.run_id}, p ${p}, relative prediction error ${d.error.toFixed(2)} percent`);
        }
      }
      slider.addEventListener("input",render);new ResizeObserver(render).observe(root);render();
    })();
  </script>
  </div>'''.replace("__DATA__", data_json).replace("__HOLDOUT__", holdout_json)
    TARGET.write_text(fragment, encoding="utf-8")
    print(TARGET)


if __name__ == "__main__":
    main()
