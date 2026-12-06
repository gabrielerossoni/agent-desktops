"""Old PID-only and previous-creation mappings cannot block a fresh owned app."""
from agentdesktops.tests.live_gate_faults import main
if __name__=='__main__':main(('pid-reuse',))
