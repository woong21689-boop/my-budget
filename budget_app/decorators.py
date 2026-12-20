import functools
import sys
import time
from typing import Callable, Any


class BudgetError(Exception):
    """우리 프로그램에서 발생하는 친절한 에러(원인 + 해결 힌트)"""
    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


def handle_errors_and_log(func: Callable[..., Any]) -> Callable[..., Any]:
    """공통 관심사(예외 처리 + 실행 시간 측정)를 담당하는 데코레이터"""
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        start_time = time.perf_counter()
        try:
            return func(*args, **kwargs)
        except BudgetError as e:
            print(f"[오류] {e.message}")
            if e.hint:
                print(f"[힌트] {e.hint}")
            sys.exit(1)  # 오류 종료 코드는 0이 아닌 값!
        except KeyboardInterrupt:
            print("\n[안내] 사용자에 의해 작업이 취소되었습니다.")
            sys.exit(1)
        except Exception as e:
            print(f"[오류] 예상치 못한 문제가 발생했습니다: {e}")
            print("[힌트] 입력값이나 데이터 파일 형식을 다시 확인해 주세요.")
            sys.exit(1)
        finally:
            elapsed = (time.perf_counter() - start_time) * 1000
            # 필요 시 실행 시간 확인용 (너무 시끄럽지 않게 디버그 주석 또는 간단 출력 가능)
            _ = elapsed
    return wrapper