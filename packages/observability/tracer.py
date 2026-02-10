# packages/observability/tracer.py
import time
import copy
from typing import Callable, Dict, Any, List


class Tracer:
    def __init__(self):
        self._events: List[Dict[str, Any]] = []

    def node(self, name: str) -> Callable:
        """
        用法：
        g.add_node("intake", tracer.node("intake")(fn))
        """
        def wrapper(fn: Callable[[Dict], Dict]):
            def wrapped(state: Dict) -> Dict:
                start = time.time()
                before = copy.deepcopy(state)

                result = fn(state)

                after = copy.deepcopy(result)
                cost_ms = int((time.time() - start) * 1000)

                self._events.append({
                    "node": name,
                    "cost_ms": cost_ms,
                    "branch": result.get("branch"),
                    "retry_count": result.get("retry_count"),
                    "need_clarify": result.get("need_clarify"),
                    "risk_level": result.get("risk_level"),
                })

                return result
            return wrapped
        return wrapper

    def flush_turn(self, state: Dict) -> List[Dict]:
        """
        每轮对话结束后调用
        """
        events = self._events
        self._events = []

        # 可选：挂回 state，方便 eval / debug
        state["_trace_events"] = events
        return events
