# Repository instructions

## Project context

# 이 저장소에서 일하는 에이전트에게

- 코드를 쓰기 전에 SPEC.md를 읽는다. SPEC에 없는 기능은 마음대로 만들지 않는다.
- src/ 안에서 dict, set, 내장 hash()를 쓰지 않는다.
- Python 표준 라이브러리만 쓴다. 샘플 저장소의 정답을 베끼지 않는다.
- Makefile, Dockerfile, compose.yml은 바꾸지 않는다.
- 코드를 고친 뒤에는 make test를 돌리고 결과를 보여 준다.
- 테스트가 실패하면 테스트가 아니라 코드를 고친다.
- 이슈마다 develop에서 feature/<이슈번호>-<이름> 브랜치를 만든다.
- 끝나면 커밋하고 develop에 머지한 뒤 push하고, 이슈에 댓글을 남긴다.
- 커밋 메시지는 "Step N: 한 일 (#이슈번호)" 형식으로 쓴다.
