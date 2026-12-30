"""Run once after installing: lets every chapter import the others."""
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FOLDERS = ["shared", "part1_foundations", "part2_agents",
           "part3_langgraph", "part4_rag", "part5_observability",
           "part6_production", "part7_guardrails_gateway",
           "part8_mcp_deep_agents",
           "part9_deployment"]

if __name__ == "__main__":
    target = Path(sysconfig.get_paths()["purelib"]) / "genai_book.pth"
    target.write_text("".join(f"{ROOT / name}\n" for name in FOLDERS))
    print("Added", len(FOLDERS), "folders to", target)
