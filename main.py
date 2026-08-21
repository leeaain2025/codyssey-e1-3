import json
import os
import time

CROSS, X, UNDECIDED = "Cross", "X", "UNDECIDED"
ALIASES = {"+": CROSS, "cross": CROSS, "x": X}
EPSILON = 1e-9
REPEAT = 10
PERF_SIZES = (3, 5, 13, 25)
LINE = "#" + "-" * 55

ERR = "[❌ 오류] "

class DataError(Exception):
    pass


class Matrix:
    def __init__(self, rows):
        self.rows = [list(row) for row in rows]
        self.size = len(self.rows)

    def get(self, r, c):
        return self.rows[r][c]

    def set(self, r, c, value):
        self.rows[r][c] = float(value)

    def __getitem__(self, r):
        return self.rows[r]

    def flat(self):
        return [v for row in self.rows for v in row]

    def lines(self):
        return [" ".join(cell(v) for v in row) for row in self.rows]


def banner(text):
    print(LINE)
    print(f"# {text}")
    print(LINE)


def cell(value):
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def fscore(value):
    return repr(float(value))


def build_matrix(raw, size=None, where="데이터"):
    if not isinstance(raw, list) or not raw or not all(isinstance(r, list) for r in raw):
        raise DataError(f"{where}: 2차원 배열이 아닙니다.")
    widths = {len(row) for row in raw}
    if len(widths) != 1:
        raise DataError(f"{where}: 행마다 열 개수가 다릅니다 {sorted(widths)}.")
    width = widths.pop()
    if width != len(raw):
        raise DataError(f"{where}: 정사각 행렬이 아닙니다 ({len(raw)}행 {width}열).")
    if size is not None and width != size:
        raise DataError(f"{where}: 크기 불일치 (기대 {size}×{size}, 실제 {len(raw)}×{width}).")
    for row in raw:
        for value in row:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise DataError(f"{where}: 숫자가 아닌 값 -> {value!r}")
    return Matrix([[float(v) for v in row] for row in raw])


def normalize(raw):
    label = ALIASES.get(raw.strip().lower()) if isinstance(raw, str) else None
    if label is None:
        raise DataError(f"라벨 정규화 실패: 알 수 없는 라벨 -> {raw!r}")
    return label


def mac(pattern, filt):
    if pattern.size != filt.size:
        raise DataError(f"MAC 크기 불일치: 패턴 {pattern.size}×{pattern.size}, 필터 {filt.size}×{filt.size}")
    total = 0.0
    for r in range(pattern.size):
        for c in range(pattern.size):
            total += pattern[r][c] * filt[r][c]
    return total


def mac_flat(pattern, filt):
    if len(pattern) != len(filt):
        raise DataError(f"MAC 크기 불일치: 패턴 {len(pattern)}개, 필터 {len(filt)}개")
    total = 0.0
    for i in range(len(pattern)):
        total += pattern[i] * filt[i]
    return total


def measure(func, a, b, repeat=REPEAT):
    score, total, best = 0.0, 0.0, None
    for _ in range(repeat):
        start = time.perf_counter()
        score = func(a, b)
        elapsed = time.perf_counter() - start
        total += elapsed
        best = elapsed if best is None else min(best, elapsed)
    return score, total / repeat * 1000, best * 1000


def decide(score_a, score_b, label_a, label_b):
    if abs(score_a - score_b) < EPSILON:
        return UNDECIDED
    return label_a if score_a > score_b else label_b


def generate_cross(size):
    mid = size // 2
    return Matrix([[1.0 if r == mid or c == mid else 0.0 for c in range(size)] for r in range(size)])


def generate_x(size):
    return Matrix([[1.0 if r == c or r + c == size - 1 else 0.0 for c in range(size)] for r in range(size)])


def read_matrix(title, size):
    while True:
        print(f"{title} ({size}줄 입력, 공백 구분)")
        rows = []
        for _ in range(size):
            parts = input().strip().split()
            if len(parts) != size:
                print(f"{ERR}: 각 줄에 {size}개의 숫자를 공백으로 구분해 입력하세요. (입력된 값 {len(parts)}개)")
                break
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                print(f"{ERR}: 숫자로 변환할 수 없는 값이 있습니다 -> {' '.join(parts)}")
                break
        if len(rows) == size:
            return Matrix(rows)
        print(f"{title}를 처음부터 다시 입력해 주세요.\n")


def perf_table(cases):
    print(f"{'크기':<8} {'평균 시간(ms)':>14} {'최소 시간(ms)':>14} {'연산 횟수':>10}")
    print("-" * 54)
    for size, pattern, filt in cases:
        label = f"{size}×{size}"
        try:
            _, average, best = measure(mac, pattern, filt)
        except DataError as error:
            print(f"{label:<8} {error}")
            continue
        print(f"{label:<8} {average:>14.4f} {best:>14.4f} {size * size:>10}")


def size_of(key):
    parts = key.split("_")
    if len(parts) < 3 or parts[0] != "size" or not parts[1].isdigit():
        raise DataError(f"{ERR} 패턴 키 형식: '{key}' (기대 형식: size_{{N}}_{{idx}})")
    return int(parts[1])


def sort_key(key):
    parts = key.split("_")
    size = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    index = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    return size, index, key


def load_filters(raw):
    if not isinstance(raw, dict):
        raise DataError("data.json: 'filters'가 객체가 아닙니다.")
    filters = {}
    for key, entry in raw.items():
        parts = key.split("_")
        if len(parts) != 2 or parts[0] != "size" or not parts[1].isdigit() or not isinstance(entry, dict):
            print(f"{ERR} 필터 항목 형식 '{key}'")
            continue
        size = int(parts[1])
        table = {}
        for label, matrix in entry.items():
            try:
                table[normalize(label)] = build_matrix(matrix, size, f"filters.{key}.{label}")
            except DataError as error:
                print(f"  ! 무시: {error}")
        if CROSS in table and X in table:
            filters[size] = table
            print(f"  ✓ {key} 필터 로드 완료 ({CROSS}, {X})")
        else:
            print(f"  ! 무시: '{key}'에 Cross/X 필터가 모두 있지 않습니다.")
    return filters


def analyze(key, entry, filters):
    record = {"key": key, "status": "FAIL", "reason": "", "cross": None, "x": None, "verdict": None, "expected": None}
    try:
        size = size_of(key)
        if not isinstance(entry, dict) or "input" not in entry or "expected" not in entry:
            raise DataError("'input'/'expected' 키를 가진 객체가 아닙니다.")
        if size not in filters:
            raise DataError(f"size_{size} 필터를 찾을 수 없습니다.")
        pattern = build_matrix(entry["input"], size, f"patterns.{key}.input")
        record["expected"] = normalize(entry["expected"])
        record["cross"] = mac(pattern, filters[size][CROSS])
        record["x"] = mac(pattern, filters[size][X])
        record["verdict"] = decide(record["cross"], record["x"], CROSS, X)
        gap = fscore(abs(record["cross"] - record["x"]))
        if record["verdict"] == record["expected"]:
            record["status"] = "PASS"
        elif record["verdict"] == UNDECIDED:
            record["reason"] = f"동점(UNDECIDED) 처리 규칙 - |Cross-X| = {gap} < {EPSILON}"
        else:
            record["reason"] = f"판정 {record['verdict']} ≠ expected {record['expected']}"
    except DataError as error:
        record["reason"] = str(error)
    return record


def perf_cases(filters, patterns):
    cases = []
    for size in PERF_SIZES:
        filt = filters.get(size, {}).get(CROSS) or generate_cross(size)
        pattern = None
        for key in sorted(patterns, key=sort_key):
            try:
                if size_of(key) == size:
                    pattern = build_matrix(patterns[key]["input"], size, key)
                    break
            except (DataError, TypeError, KeyError):
                continue
        cases.append((size, pattern or generate_cross(size), filt))
    return cases


def mode_user_input():
    banner("[1] 필터 입력")
    filter_a = read_matrix("필터 A", 3)
    filter_b = read_matrix("필터 B", 3)
    print("\n저장 확인")
    print("  필터 A: " + " / ".join(filter_a.lines()))
    print("  필터 B: " + " / ".join(filter_b.lines()))

    print()
    banner("[2] 패턴 입력")
    pattern = read_matrix("패턴", 3)
    print("\n저장 확인")
    print("  패턴  : " + " / ".join(pattern.lines()))

    print()
    banner("[3] MAC 결과")
    score_a, avg_a, min_a = measure(mac, pattern, filter_a)
    score_b, avg_b, min_b = measure(mac, pattern, filter_b)
    verdict = decide(score_a, score_b, "A", "B")
    print(f"A 점수 : {fscore(score_a)}")
    print(f"B 점수 : {fscore(score_b)}")
    print(f"연산 시간 (평균/{REPEAT}회) : A {avg_a:.4f} ms / B {avg_b:.4f} ms")
    print(f"연산 시간 (최소/{REPEAT}회) : A {min_a:.4f} ms / B {min_b:.4f} ms")
    if verdict == UNDECIDED:
        print(f"판정 : 판정 불가 (|A-B| = {fscore(abs(score_a - score_b))} < {EPSILON})")
    else:
        print(f"판정 : {verdict}")

    print()
    banner(f"[4] 성능 분석 (3×3, 평균/{REPEAT}회)")
    perf_table([(3, pattern, filter_a)])


def mode_json(path):
    if not os.path.exists(path):
        print(f"파일을 찾을 수 없습니다: {path}")
        return
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (json.JSONDecodeError, OSError) as error:
        print(f"data.json 을 읽을 수 없습니다: {error}")
        return
    if not isinstance(data, dict) or "filters" not in data or "patterns" not in data:
        print(f"{ERR} -> data.json 스키마: 최상위에 'filters'와 'patterns'가 있어야 합니다.")
        return
    if not isinstance(data["patterns"], dict):
        print(f"{ERR} -> data.json 스키마: 'patterns'가 객체가 아닙니다.")
        return

    banner("[1] 필터 로드")
    try:
        filters = load_filters(data["filters"])
    except DataError as error:
        print(f"필터 로드 실패: {error}")
        return
    if not filters:
        print("사용 가능한 필터가 없습니다.")
        return

    print()
    banner("[2] 패턴 분석 (라벨 정규화 적용)")
    patterns = data["patterns"]
    records = []
    for key in sorted(patterns, key=sort_key):
        record = analyze(key, patterns[key], filters)
        records.append(record)
        print(f"--- {key} ---")
        if record["cross"] is None:
            print(f"  {record['status']} | 사유: {record['reason']}")
            continue
        print(f"  {CROSS} 점수 : {fscore(record['cross'])}")
        print(f"  {X} 점수 : {fscore(record['x'])}")
        result = f"  판정 : {record['verdict']} | expected: {record['expected']} | {record['status']}"
        print(result + (f" ({record['reason']})" if record["status"] == "FAIL" else ""))

    print()
    banner(f"[3] 성능 분석 (평균/{REPEAT}회)")
    perf_table(perf_cases(filters, patterns))

    print()
    banner("[4] 결과 요약")
    failed = [r for r in records if r["status"] == "FAIL"]
    print(f"총 테스트 : {len(records)}개")
    print(f"통과 : {len(records) - len(failed)}개")
    print(f"실패 : {len(failed)}개")
    if failed:
        print("실패 케이스 :")
        for record in failed:
            print(f"  - {record['key']}: {record['reason']}")
    else:
        print("실패 케이스 : 없음")
    print('\n(상세 원인 분석 및 복잡도 설명은 README.md 의 "결과 리포트" 섹션에 작성)')


def mode_generator():
    banner("[보너스] 패턴 생성기")
    while True:
        raw = input("생성할 크기 N을 입력하세요 (홀수 권장, 0 입력 시 취소): ").strip()
        if raw == "0":
            return
        if raw.isdigit() and int(raw) >= 3:
            break
        print(f"{ERR} 3 이상의 정수를 입력하세요.")

    size = int(raw)
    cross, x_pattern = generate_cross(size), generate_x(size)
    for name, matrix in ((CROSS, cross), (X, x_pattern)):
        print(f"\n[{name} {size}×{size}]")
        for line in matrix.lines():
            print("  " + line)

    print("\n생성된 패턴으로 MAC 자기 점수 확인")
    print(f"  Cross × Cross = {fscore(mac(cross, cross))}")
    print(f"  Cross × X     = {fscore(mac(cross, x_pattern))}")
    print(f"  X × X         = {fscore(mac(x_pattern, x_pattern))}")

    print(f"\n성능 분석 재활용 ({size}×{size})")
    perf_table([(size, cross, cross)])


def mode_benchmark():
    banner(f"[보너스] 최적화 성능 비교 (2D vs 1D, 평균/{REPEAT}회)")
    print(f"{'크기':<8} {'2D 평균(ms)':>14} {'1D 평균(ms)':>14} {'개선율':>9} {'연산 횟수':>10}")
    print("-" * 64)
    for size in PERF_SIZES:
        pattern = generate_cross(size)
        filt = generate_cross(size)
        score_2d, avg_2d, _ = measure(mac, pattern, filt)
        score_1d, avg_1d, _ = measure(mac_flat, pattern.flat(), filt.flat())
        label = f"{size}×{size}"
        if abs(score_2d - score_1d) >= EPSILON:
            print(f"{label:<8} 점수 불일치! 2D={score_2d} 1D={score_1d}")
            continue
        ratio = (avg_2d - avg_1d) / avg_2d * 100 if avg_2d else 0.0
        print(f"{label:<8} {avg_2d:>14.4f} {avg_1d:>14.4f} {ratio:>8.1f}% {size * size:>10}")
    print(f"\n※ 동일 입력(생성된 Cross 패턴/필터), 동일 반복 횟수({REPEAT}회), 점수 일치 검증 포함.")


def main():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")
    modes = {"1": mode_user_input, "2": lambda: mode_json(path), "3": mode_generator, "4": mode_benchmark}
    print("=== Mini NPU Simulator ===")
    while True:
        print("\n[모드 선택]")
        print("1. [모드1] 사용자 입력 (3x3)")
        print("2. [모드2] data.json 분석")
        print("3. [보너스] 패턴 생성기")
        print("4. [보너스] 최적화 성능 비교 (2D vs 1D)")
        print("0. 종료")
        try:
            choice = input("선택 : ").strip()
            print()
            if choice == "0":
                print("프로그램을 종료합니다.")
                return
            if choice in modes:
                modes[choice]()
            else:
                print(f"{ERR} 0, 1, 2, 3, 4 중에서 선택하세요.")
        except EOFError:
            print("\n입력이 종료되어 프로그램을 마칩니다.")
            return


if __name__ == "__main__":
    main()
