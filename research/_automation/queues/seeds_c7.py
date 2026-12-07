"""C7: ще два зерна для базового й донавченого детекторів (research/core/C7_seeds/PLAN.md). Не запускалося."""
from run_queue import Step

COMMON = ["--model", "google/gemma-2-2b", "--lora-r", "16", "--lr", "1e-4", "--epochs", "3", "--batch-size", "4",
          "--grad-accum", "4", "--dtype", "bfloat16", "--attn", "eager"]
STEPS = [Step(name=f"{base}, зерно {seed}", group=str(seed),
              cmd=["research/01_techniques/train_text_techniques.py", *COMMON, "--seed", str(seed),
                   "--run", f"{base}_s{seed}", *extra])
         for seed in (2027, 2028)
         for base, extra in (("gemma2_2b_lora_v1", []), ("gemma2_2b_lora_aug_v1", ["--augment-translations"]))]
STEPS.append(Step(name="Зведення за зернами", cmd=["research/core/C7_seeds/analyze_seeds.py", "--run", "seeds_c7_v1"]))
