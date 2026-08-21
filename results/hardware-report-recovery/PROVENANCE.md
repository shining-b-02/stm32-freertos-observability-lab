# Hardware report recovery provenance

이 디렉터리는 삭제된 raw telemetry를 재생성한 것이 아닙니다. 최종 결과보고서에 남아 있던 condition별 중앙값과 stack 표를 구조화해 보존한 복구 자료입니다.

## 보존된 항목

- 설정 synthetic load 0%, 25%, 50%
- condition당 보고된 반복 횟수 3회
- scheduler period-error rolling p99 보고 중앙값
- ISR-to-task rolling p99 보고 중앙값
- SPI start-to-task-resume rolling p99 보고 중앙값
- free/minimum-ever heap 보고값
- UART/SPI error와 button queue drop 보고값
- load 50%에서 보고된 minimum free stack words

## 복구할 수 없는 항목

- 9개 run의 원본 UART telemetry
- Run 1~3 개별 대표값과 min/max·IQR
- 실제 `cpu-load` task runtime share
- Raw file SHA-256와 정확한 capture timestamp
- Accepted button event의 정확한 개수
- 역사적 결과에 사용한 run-level reduction 절차

`scripts/aggregate_hardware_runs.py`는 앞으로 수집되는 raw file에서 위 값을 자동 계산하지만, 삭제된 과거 data에 적용됐다고 주장하지 않습니다.
