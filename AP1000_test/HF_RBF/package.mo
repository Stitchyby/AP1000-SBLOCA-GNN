within TRANSFORM.AP1000_test;
package HF_RBF "Henry-Fauske自适应RBF快速破口模型"
  extends Modelica.Icons.Package;

  annotation (Documentation(info="<html>
<p>本包把Python中训练完成的Henry-Fauske双层RBF快速预测器转换为纯Modelica实现。</p>
<p>在线计算只包含固定数组、高斯函数和基本算术，不调用Python或外部水物性程序。</p>
<p>当前参数数据库固定采用101325 Pa大气背压、Cne=0.025，质量流量组件默认采用Cd=1.10。</p>
</html>"));
end HF_RBF;
