# 폐쇄망 개발 — 개발자 매뉴얼

[← 목차](./README.md)

폐쇄망 안에서 PEP 에 기능을 더하고 K8S 에 배포하는 **개발자**를 위한 문서입니다.

![흐름](./images/airgap-01-flow.png)

| 하려는 일 | 볼 곳 |
|---|---|
| 처음 소스를 들여와 저장소 만들기 | [1](#1-복사해-올-것) → [2](#2-처음-한-번--저장소-만들기) |
| 이미 소스를 복사해 개발하고 있음 | [2 끝의 안내](#이미-소스를-복사해-개발하고-있다면) |
| 화면·API 만들기 | [3](#3-개발하기) |
| 고친 것을 배포하기 | [4](#4-배포하기) |
| 외부 새 버전 반영하기 | [5](#5-외부-새-버전-반영하기) |

**세 가지만 지키면 됩니다.**

1. 안에서 만든 것은 밖으로 나가지 않습니다. 코드, 로그, 화면 캡처, DB 백업 모두 같습니다.
2. 밖의 소스는 **다른 폴더에 복사**해 온 뒤 병합합니다. 사내 저장소에 덮어쓰지 않습니다.
3. 사내 코드는 **정해진 네 폴더**에만 둡니다. 그래야 외부가 바뀌어도 흔들리지 않습니다.

> v2.49.2 로 확인했습니다. 그림은 v2.40.0 으로 시작해 v2.49.2 로 올린 예입니다.
> `gitlab.corp.example`, `registry.corp.example`, `nexus.corp.example` 은 예시 주소입니다. 사내 주소로 바꿔 읽으세요.

## 1. 복사해 올 것

![반입 폴더](./images/airgap-02-files.png)

1. [릴리스 목록](https://github.com/riverjin839/devops_management/releases)에서 최신 버전의 **Source code (zip)** 을 받아 풉니다. v2.23.1 이상이어야 합니다.
2. docker 가 있는 외부망 PC 에서, 푼 폴더 안에서 이미지를 묶습니다. 디스크 여유 20GB 가 필요합니다.

```bash
bash docs/airgap-dev-guide/kit/internal/scripts/export-images.sh
```

3. 두 폴더를 폐쇄망으로 **폴더째** 복사합니다. 이 문서에서는 `/data/import` 에 두었다고 하겠습니다.

`main` 브랜치 소스는 가져오지 마세요. 버전 번호가 같아도 내용이 다를 수 있습니다.

## 2. 처음 한 번 — 저장소 만들기

```bash
VER=X.Y.Z                                   # 복사해 온 버전
SRC=/data/import/devops_management-$VER

git init -b main pep && cd pep
bash $SRC/docs/airgap-dev-guide/kit/internal/scripts/import-source.sh $SRC
git reset --hard upstream/v$VER

# 사내 폴더 추가
cp -r docs/airgap-dev-guide/kit/. .
echo $VER > internal/UPSTREAM_VERSION
sed -i "s/UPSTREAM: \".*\"/UPSTREAM: \"$VER\"/" internal/ci/.gitlab-ci.yml

# 외부 코드에 넣는 두 줄
sed -i "1i import { internalRoutes } from '@/internal/routes'; // 사내 확장" frontend/src/App.tsx
sed -i 's|^\( *\)<Route path="\*" element={<Navigate to="/" replace />} />|\1{internalRoutes}\n&|' frontend/src/App.tsx
git diff frontend/src/App.tsx
```

![저장소 만들기](./images/airgap-03-setup.png)

초록색 `+` 줄이 **정확히 두 줄**이어야 합니다.

이어서 예시 주소를 사내 주소로 바꿉니다. `<…>` 세 곳을 채우세요.

```bash
grep -rl 'corp\.example' internal backend/internal deploy/internal | xargs sed -i \
  -e 's/registry\.corp\.example/<사내 레지스트리>/g' \
  -e 's/gitlab\.corp\.example/<사내 Git>/g' \
  -e 's/nexus\.corp\.example/<사내 Nexus>/g'
```

### 유출 차단을 켜고 올리기

아래 네 줄은 **개발자마다** 한 번씩 합니다.

```bash
git config --global url."file:///push-disabled/".pushInsteadOf "https://github.com/"
git config --global --add url."file:///push-disabled/".pushInsteadOf "git@github.com:"
git config core.hooksPath internal/hooks
git config rerere.enabled true
```

커밋하고 검사한 뒤 소스와 이미지를 사내로 올립니다.

```bash
git add -A && git commit -m "chore: 사내 확장 경로 추가"
internal/scripts/check-boundary.sh
git remote add origin https://gitlab.corp.example/platform/pep.git
git push -u origin main && git push origin upstream/v$VER

docker login registry.corp.example
internal/scripts/import-images.sh $VER /data/import/pep-images-$VER
```

![검사와 차단](./images/airgap-04-guard.png)

사내 Git 이 아닌 곳으로 push 하면 위처럼 거부됩니다. 실수를 막는 장치이고, 실제 차단은 방화벽이 맡습니다.

### 이미 소스를 복사해 개발하고 있다면

저장소를 새로 만들지 않아도 됩니다. 처음 복사했던 버전을 기준으로 기록해 두면, 그 뒤로는 [5](#5-외부-새-버전-반영하기)대로 병합할 수 있습니다. 복사해 온 소스의 `docs/airgap-dev-guide/index.html` 을 브라우저로 열어 **4.5** 를 따라 하세요.

## 3. 개발하기

### 띄우기

```bash
export REGISTRY=registry.corp.example UPSTREAM=$(cat internal/UPSTREAM_VERSION)
docker compose -f internal/dev/compose.yml up
```

`http://localhost:5173` 을 엽니다. 처음에는 `admin` / `admin` 으로 들어가고, 바로 비밀번호를 바꾸고 이메일·IP·좌석을 넣어야 다음으로 넘어갑니다.

![첫 로그인](./images/airgap-05-first-login.png)

소스를 저장하면 화면과 API 에 바로 반영됩니다. 예약 작업을 고쳤을 때만 worker 를 다시 띄웁니다.

```bash
docker compose -f internal/dev/compose.yml restart worker
```

### 어디에 쓰나

![사내 폴더](./images/airgap-06-paths.png)

예제 「자산 메모」가 처음부터 들어 있습니다. **이 파일들을 복사해 이름을 바꾸는 것**으로 시작하세요.

| 순서 | 파일 | 할 일 |
|---|---|---|
| 1 | `backend/internal/models.py` | 테이블. 이름은 `int_` 로 시작 |
| 2 | `backend/internal/routers/<기능>.py` | API. 주소는 `/api/v1/internal/…` |
| 3 | `backend/internal/asgi.py` | 만든 라우터 등록 |
| 4 | `backend/internal/tests/` | 로그인 없음, 권한 부족, 정상 동작 |
| 5 | `frontend/src/internal/<기능>Api.ts` | API 호출 |
| 6 | `frontend/src/internal/<기능>Page.tsx` | 화면. 주소는 `/internal/…` |
| 7 | `routes.tsx` · `register.ts` | 화면 주소와 메뉴 이름 |

![예제 화면](./images/airgap-07-page.png)

등록한 화면은 **Ctrl+K** 에서 이름으로 찾습니다.

![화면 찾기](./images/airgap-08-search.png)

### API 찾기

사내 API 까지 담은 목록을 만들어 브라우저로 엽니다.

```bash
docker run --rm -v $PWD:/src -w /src/backend $REGISTRY/upstream/backend:$UPSTREAM \
  python ../docs/airgap-dev-guide/build_api_reference.py \
  --app internal.asgi:app --out ../internal/docs/api-reference.html
```

![API 목록](./images/airgap-09-api.png)

행을 누르면 입력값, 응답, 소스 위치가 나옵니다. 이 파일은 사내 문서이니 밖으로 내보내지 마세요.

> `http://localhost:8000/docs`(Swagger)는 폐쇄망에서 **빈 화면**입니다. 화면 파일을 인터넷에서 받아 오기 때문입니다. 위 목록을 쓰세요.

### MR 올리기 전에

```bash
C="docker compose -f internal/dev/compose.yml"
$C exec postgres createdb -U postgres k8s_monitor_test      # 처음 한 번
$C run --rm test
$C exec frontend sh -c "npx eslint src/internal --max-warnings 0 && npx tsc --noEmit"
internal/scripts/check-boundary.sh
```

![검사에 걸린 예](./images/airgap-10-blocked.png)

위는 외부 코드를 직접 고쳐서 걸린 예입니다. 먼저 사내 폴더로 옮길 수 있는지 봅니다. 꼭 고쳐야 한다면 가장 작게 고치고 `internal/core-patches.txt` 에 그 파일 경로를 적습니다.

## 4. 배포하기

첫 배포라면 비밀 값과 레지스트리 로그인을 먼저 만들어야 합니다. `docs/airgap-dev-guide/index.html` 의 **8.1** 을 따라 하세요.

그다음부터는 병합된 `main` 에서 한 줄입니다. 번호는 배포할 때마다 1씩 올립니다.

```bash
git switch main && git pull
internal/scripts/redeploy.sh 1
git tag deploy/$(cat internal/UPSTREAM_VERSION)-int.1 && git push origin --tags
```

![재배포](./images/airgap-11-deploy.png)

- 노란 부분이 방금 배포한 버전입니다. `외부 버전-int.번호` 입니다.
- backend, celery 3개, frontend 가 **모두 같은 번호**인지 보세요.
- `ollama` 는 기본으로 꺼 둔 것이라 `<none>` 이 정상입니다.
- 화면은 `http://<노드 IP>:30080` 입니다.

### 되돌리기

```bash
git switch --detach deploy/<이전 태그>
SKIP_BUILD=1 internal/scripts/redeploy.sh <이전 번호>
```

사내 코드만 바꾼 배포는 이것으로 끝납니다. **외부 버전을 올린 배포**를 되돌릴 때는 DB 도 백업으로 복원해야 합니다(`index.html` **8.4**).

## 5. 외부 새 버전 반영하기

월 1회 정도면 충분합니다. 중간 버전은 건너뛰어도 됩니다. [1](#1-복사해-올-것)과 같이 새 버전을 복사해 온 뒤, 새 소스의 `CHANGELOG.md` 에서 바뀐 점을 먼저 읽습니다.

```bash
VER=X.Y.Z      # 새로 복사해 온 버전
git switch main && git pull && git fetch --tags && git switch -c sync/v$VER
internal/scripts/import-source.sh /data/import/devops_management-$VER
internal/scripts/import-images.sh $VER /data/import/pep-images-$VER
git merge --no-ff upstream/v$VER

echo $VER > internal/UPSTREAM_VERSION
sed -i "s/UPSTREAM: \".*\"/UPSTREAM: \"$VER\"/" internal/ci/.gitlab-ci.yml
git commit -am "chore: 외부 v$VER 기준으로 갱신"
internal/scripts/check-boundary.sh
git push -u origin sync/v$VER upstream/v$VER
```

![새 버전 병합](./images/airgap-12-update.png)

**외부에서 없어진 파일** 수가 예상보다 많으면 복사가 덜 된 것입니다. `git tag -d upstream/v$VER` 로 지우고 폴더째 다시 복사하세요.

1. MR 을 열고 테스트가 통과하는지 봅니다.
2. 검증 환경에 **운영 DB 백업을 복원**하고 배포해 확인합니다. 빈 DB 로는 데이터 문제가 보이지 않습니다.
3. MR 을 병합하고, 운영 DB 를 백업한 뒤 `redeploy.sh 1` 을 돌립니다. 외부 버전이 바뀌면 번호는 1부터 다시 셉니다.

잘못되면 `sync/…` 브랜치를 버리면 됩니다. 그동안 `main` 은 그대로입니다.

## 막힐 때

| 증상 | 할 일 |
|---|---|
| 「이미 등록된 … 보다 새 버전이 아니다」 | 복사해 온 버전을 확인. 더 새 버전만 등록됩니다 |
| 「복사가 덜 됐다」 | 점(.)으로 시작하는 파일까지 폴더째 다시 복사 |
| `App.tsx` 에서 병합 충돌 | `git checkout --theirs frontend/src/App.tsx` 뒤 [2](#2-처음-한-번--저장소-만들기)의 두 줄 명령을 다시 실행 |
| 「images.txt 에 없는 이미지」 | `internal/images.txt` 에 더하고 그 이미지를 반입 |
| 화면이 하얗고 「사내 메뉴 등록 실패」 | `register.ts` 의 메뉴 그룹 이름 확인 |
| `ImagePullBackOff` | 레지스트리에 이미지가 있는지, 로그인 비밀이 있는지 확인 |
| 고친 화면이 안 보임 | 배포 번호를 확인한 뒤 강력 새로고침 |
| 예약 작업이 옛 코드로 돎 | `redeploy.sh` 로 다시 배포 |

더 자세한 내용(DB 규칙, 권한, 예약 작업, 유출 방지)은 복사해 온 소스의 `docs/airgap-dev-guide/index.html` 에 있습니다.

> **아직 확인하지 못한 것**: 실제 이미지를 묶고 올리기, 실제 노드에서 파드가 뜨는 것, 개발용 compose 띄우기, GitLab 파이프라인. 재배포 그림은 그래서 예시 출력입니다. 처음에는 검증 환경에서 해 보세요.
