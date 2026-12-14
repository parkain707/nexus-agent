# Nexus-Agent

[English](README.md) · [한국어](README_KO.md) · [日本語](README_JA.md)

[![CI](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/parkain707/nexus-agent/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Nexus-Agent는 터미널과 로컬 웹 대시보드에서 사용하는 Python 코딩 에이전트입니다. 모델이 요청한 도구를 실행하고 결과를 돌려주면 모델이 다음 작업을 결정합니다. 오프라인 예제는 미리 정한 응답으로 같은 과정을 재현합니다.

## API 키 없이 시작하기

Python 3.10~3.12 가상환경을 새로 만들고 활성화한 뒤 아래 명령을 실행하세요.

```sh
git clone https://github.com/parkain707/nexus-agent.git
cd nexus-agent
python -m pip install .
python examples/quickstart.py
```

예제는 임시 폴더에 Python 파일을 쓴 뒤 다시 읽습니다. `1 | print('Hello from Nexus-Agent!')`가 보이면 두 도구가 동작한 것입니다. 작업 순서는 미리 정해져 있습니다.

```sh
nexus-agent tools
nexus-agent run --provider mock "hello"
nexus-agent web --no-browser
```

마지막 명령이 출력한 주소를 여세요. 기본 주소는 `http://127.0.0.1:8000`입니다. **Mock**을 선택하고 `hello`를 입력한 뒤 실행하면 상태가 **COMPLETED**로 바뀝니다. 서버는 Ctrl+C로 종료합니다.

> **격리된 작업 공간에서 실행하세요.** 모의 실행에서도 파일 쓰기, Git 작업, 셸 명령이 사용자 권한으로 실행될 수 있습니다. 명령 필터에는 프로세스 격리 기능이 없습니다. 대시보드에는 로그인이 없고 모든 연결에 실행 기록이 전달되므로 로컬에서만 사용하세요. 외부 모델을 사용할 때는 도구 출력까지 전송해도 되는지 확인하세요.

## 모델 연결하기

터미널이나 대시보드를 실행하기 전에 제공자에 맞는 환경 변수를 설정하세요. 외부 API는 비용이 발생할 수 있습니다. 처음에는 별도 작업 폴더에서 반복 횟수를 작게 설정하세요.

| 제공자 | 기본 모델 | 설정 |
| --- | --- | --- |
| `mock` | 미리 정한 응답 | 키 불필요 |
| [`groq`](https://console.groq.com/docs/openai) | `llama-3.3-70b-versatile` | `GROQ_API_KEY` |
| `openai` | `gpt-4o` | `OPENAI_API_KEY` |
| [`deepseek`](https://api-docs.deepseek.com/) | `deepseek-flash` | `DEEPSEEK_API_KEY` |
| [`ollama`](https://docs.ollama.com/api/openai-compatibility) | `llama3.2` | 로컬 포트 11434 |
| `vllm` | `--model` 지정 | 로컬 포트 8000 |

```sh
nexus-agent run --provider groq --max-iters 3 "README_KO.md를 읽고 설치 순서를 요약해 줘"
```

`--model`로 기본 모델을 변경할 수 있습니다. `nexus-agent config --provider groq`를 실행하면 CLI 설정을 평문 `.env`에 저장합니다. 이 파일은 가급적 작업 폴더 밖에 보관하고 공개하지 마세요. 신뢰하는 파일만 `nexus-agent run --env-file .env "hello"`로 불러오세요. 명령행의 제공자 옵션이 저장된 선택보다 우선하며, 키는 환경 변수 값이 파일 값보다 우선합니다. 대시보드는 서버의 환경 변수를 사용합니다.

Gemini와 Anthropic 어댑터는 현재 텍스트만 반환합니다. Gemini 키가 있으면 Anthropic 요청이 Gemini로 전환될 수 있습니다. 도구가 필요하면 [함수 호출](https://console.groq.com/docs/tool-use/local-tool-calling)을 지원하는 모델을 선택하세요.

## 작업 처리 과정

1. 에이전트가 목표와 도구 명세를 모델에 전달합니다.
2. 호출별로 결과를 연결합니다. 파일을 찾지 못하거나 Python 구문 검증에 실패하거나 명령 종료 코드가 0이 아니면 오류를 모델에 전달합니다. 다음 행동은 모델 응답에 따라 달라집니다.
3. 동일한 호출은 세 번째부터 차단하고 그 이유를 모델에 알립니다. 최종 응답을 받거나 반복 한도에 도달하면 종료합니다.

로컬 SQLite 파일 `nexus_memory.db`에 오류 내용과 파일 스냅샷이 남을 수 있습니다. 외부에 공유하지 마세요. 변경 사항은 `git diff`와 프로젝트 테스트로 확인하세요.

## 개발 및 검증

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
nexus-agent bench
```

[통합 테스트](tests/e2e/test_autonomous_coding.py)는 명령 실패, 오류 기록, 정해진 수정, 재실행 성공을 확인합니다. [제공자 테스트](tests/test_schema_and_llm.py)는 실제 키 없이 HTTP 응답을 모의합니다. CI에서는 설치한 패키지만으로 소스 폴더 밖에서 대시보드가 열리는지도 검사합니다.

[기여 안내](CONTRIBUTING.md) · [변경 내역](CHANGELOG.md) · [사용자 도구 예제](examples/custom_tool.py) · [공개 이슈](https://github.com/parkain707/nexus-agent/issues) · [MIT 라이선스](LICENSE)
