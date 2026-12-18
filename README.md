## devopser

DevOps / 플랫폼 운영 문서 모음.

### 구성

| 폴더 | 내용 |
|---|---|
| [mlpe-study](./mlpe-study) | ML Platform Engineering 스터디 동적 다이어그램 (Archify HTML) |
| [longhorn](./longhorn) | Longhorn 구성 표준 가이드, V2(SPDK)·VM·SAN 이슈 근거 문서(원문 발췌), 노드 트러블슈팅 가이드 (재부팅 후 디바이스명 변경 /dev/sdX 이슈), V2 노드 행 장애 대응·Jenkins 이전·Longhorn 중지 런북 |
| [starrocks](./starrocks) | K8s Operator 기반 StarRocks(shared-data) 운영자·사용자 매뉴얼, 구성 흐름도 |
| [xu-cicd-separation](./xu-cicd-separation) | xu 전용 CI/CD 구축·I 지역 분리 협의 계획서, K8s 서비스 전수 조사·담당자 매핑 가이드, 서비스 인벤토리 수집기(Python) |
| [n9k-ecmp](./n9k-ecmp) | Cisco N9K 사용법과 ECMP 동작 (K8s·Cilium BGP 기준), 다이어그램 스펙 |
| [y1-ai-dataplatform](./y1-ai-dataplatform) | Y1 AI DATAPLATFORM 인프라 아키텍처 설계 제안서(상세 · 요약 · 명령어 포함), 기술 학습 문서, draw.io 그림 25종(Gliffy 호환본 포함), 그림 생성기 · Lake 현행 점검 시트 · 일괄 점검 스크립트 |
| [cilium-bandwidth-manager](./cilium-bandwidth-manager) | Cilium 1.18.4 Bandwidth Manager 적용 및 ETL Job 파드 대역폭 제어 가이드, I 지역 적용 작업 계획서, ETL 개발자 반영 가이드, 구조 흐름도 · 적용 절차 · I 지역 ETL 흐름도 · 개발자 반영 지점 (draw.io) |
| [k8s-ops-guide](./k8s-ops-guide) | K8s 운영 가이드 모음 — K8s · GPU · AIStor DAY별(Day 0~3) 점검 체크리스트(공식문서 대조), 노드 drain 무중단 가이드 (OpenEBS · Fluent Bit · OpenSearch · StarRocks · Airflow 노드 중단 시 동작, 배치 판단, PDB), Archify 다이어그램 |
| [llmops](./llmops) | LLM 서빙 최적화 스터디 주차별 정리 문서 (그림·다이어그램 중심) — 1주차: 모델 서빙 개요·Transformer, 2주차: 서빙 시스템 설계·베스트 프랙티스, 3주차: 병목 분석·필수 최적화 기법 |
| [architecture/y1-nw-review](./architecture/y1-nw-review) | Y1 네트워크 고도화 검토 요청서 (서버 배치 · Switch · Cilium), 전통 N/W 다이어그램 · Cilium 노드 다이어그램 (draw.io) |


사내 SSO에 외부 웹 애플리케이션(Python FastAPI 백엔드 + React SPA, K8s 파드로 배포)을 연동하려고 한다.
로그인 버튼을 누르면 사내 SSO로 개인 인증을 하고, 인증된 사용자 정보를 앱이 받아서 자체 세션(JWT)을 발급하는 구조다.
아래 항목을 사내 SSO 기준으로 정확히 답해줘. 모르는 항목은 추측하지 말고 "확인 필요"와 담당 부서/문서명을 적어줘.
비밀번호·client secret·인증서 개인키 같은 비밀값은 실제 값 대신 "<비밀>"로 표기해줘.

1. 프로토콜
   - 지원하는 표준: OIDC / OAuth2 / SAML 2.0 / CAS / LDAP 바인드 / 사내 전용 방식 중 무엇인가? (복수면 전부, 권장 방식 표시)
   - 제품/솔루션 이름과 버전(예: Keycloak, ADFS, 사내 자체 개발, 특정 국산 SSO 솔루션 등)

2. OIDC/OAuth2 지원 시
   - issuer URL, discovery(.well-known/openid-configuration) 주소
   - 클라이언트 등록 절차(신청서/담당 부서), redirect URI 등록 규칙
   - 지원 grant(Authorization Code, PKCE 지원 여부), id_token 서명 알고리즘(RS256 등)
   - 사용자명·이름·이메일·부서·사번이 담기는 claim 이름

3. SAML 지원 시
   - IdP 메타데이터 URL, SP 등록 절차, NameID 형식, 사용자 속성(attribute) 이름

4. 사내 전용 방식일 경우 (가장 중요)
   - 전체 로그인 흐름을 순서대로: 앱 → SSO 서버로 어떤 URL·파라미터로 보내는가, 인증 후 어떤 URL로 무엇(토큰/티켓/쿠키)을 들고 돌아오는가
   - 돌아온 토큰/티켓을 앱 서버가 검증하는 방법: 검증 API 주소·메서드·요청/응답 예시(JSON 등), 또는 로컬 검증(서명키·암호화 방식)
   - 토큰 형식(JWT 여부, 암호화 여부), 유효기간, 1회용 여부
   - 사용자 정보를 얻는 방법과 응답 필드 이름(사번, 이름, 이메일, 부서)
   - 필수 SDK/에이전트가 있는가? 있다면 언어(Java/C/Python), 배포 형태, Python에서 쓸 수 있는가, 아니면 HTTP API만으로 가능한가
   - 쿠키 기반이라면 쿠키 이름·도메인 범위(앱 도메인이 SSO 도메인 하위여야 하는지)

5. 공통
   - 로그아웃(SSO 전역 로그아웃) 방법과 URL
   - 앱 서버 → SSO 서버 통신에 필요한 네트워크 조건(방화벽 신청, 포트, 내부 CA 인증서)
   - 애플리케이션 등록·연동 신청 절차와 담당 부서
   - 리버스 프록시(nginx 등)에서 인증을 처리하고 사용자 정보를 헤더로 넘겨주는 방식도 지원하는가? 지원하면 헤더 이름
   - 가능하면 Python(또는 아무 언어) 연동 예제 코드

답변 양식: 위 번호 순서대로, 각 항목을 "값 / 근거 문서" 형태로 정리하고,
마지막에 "권장 연동 방식 한 줄 요약"과 "로그인 1회의 HTTP 요청 순서도(요청 URL·응답 예시 포함)"를 붙여줘.
