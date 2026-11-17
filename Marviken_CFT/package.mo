within TRANSFORM;
package Marviken_CFT "Marviken临界流试验的独立边界转换模型（不属于AP1000系统模型）"
  extends TRANSFORM.Icons.Package;
  annotation (Documentation(info="<html>
<p>本包用于把Marviken CFT压力容器底部测量边界转换为喷嘴连接前的局部流体状态。</p>
<p>本包与TRANSFORM.AP1000及TRANSFORM.AP1000_test没有模型继承或参数耦合。</p>
</html>"));
end Marviken_CFT;
