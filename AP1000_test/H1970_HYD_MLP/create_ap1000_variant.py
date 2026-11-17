"""Create a separate AP1000 top-level package wired to the H1 MLP break."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "AP1000_test" / "AP1000_SmallBreak_LOCA_Final.mo"
TARGET = ROOT / "AP1000_test" / "AP1000_SmallBreak_LOCA_H1970_HYD_MLP.mo"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label}, found {count}")
    return text.replace(old, new)


text = SOURCE.read_text(encoding="utf-8-sig")
text = text.replace(
    "AP1000_SmallBreak_LOCA_Final",
    "AP1000_SmallBreak_LOCA_H1970_HYD_MLP",
)

parameter_anchor = '''      parameter SI.Length D_break=0.0508*3
        "Cold-leg break diameter used by the HF-RBF break model";'''
parameter_replacement = '''      parameter SI.Length D_break=0.0508*3
        "Cold-leg break diameter used by the H1 MLP break model";
      parameter SI.Length L_break=0.2
        "H1 hydraulic path length; selected nominal, not measured AP1000 geometry";
      parameter Real K_break(min=0)=1.0
        "H1 explicit entrance/local loss coefficient; selected nominal";
      parameter SI.Length epsilon_break(min=0)=2.5e-5
        "Absolute roughness, matching the standard default of TRANSFORM pipes";
      parameter Real Cd_break(min=0)=1.0
        "Additional multiplier; unity because H1 already includes hydraulic losses";'''
text = replace_once(text, parameter_anchor, parameter_replacement, "break parameter block")

text = replace_once(
    text,
    "TRANSFORM.AP1000_test.HF_RBF.AdaptiveHFBreak breakmodel1(",
    "TRANSFORM.AP1000_test.H1970_HYD_MLP.AdaptiveH1Break breakmodel1(",
    "break component type",
)

modifier_anchor = '''      diameter=data.D_break,
      Cd=1.10,
      p_down=101325,
      limitInputs=true)'''
modifier_replacement = '''      diameter=data.D_break,
      length=data.L_break,
      K_entry=data.K_break,
      epsilon=data.epsilon_break,
      Cd=data.Cd_break,
      p_down=101325,
      limitInputs=true)'''
text = replace_once(text, modifier_anchor, modifier_replacement, "break modifier block")

TARGET.write_text(text, encoding="utf-8")
print(f"Created {TARGET}")
