# pyquickxorhash

[English](README.md) | 繁體中文

Python 的 QuickXorHash 實作：以 C 擴充模組撰寫，介面與 [`hashlib`](https://docs.python.org/zh-tw/3/library/hashlib.html) 的雜湊物件相同。

QuickXorHash 是 Microsoft Graph 為 OneDrive 與 SharePoint 上的檔案回報的雜湊值，也就是 [`quickXorHash`](https://learn.microsoft.com/zh-tw/graph/api/resources/hashes) 屬性。這個套件可以在本機算出相同的值，用來確認檔案上傳或下載後內容完整無誤。

**QuickXorHash 不是密碼學雜湊。** 它能偵測檔案的意外變動，但無法防範蓄意竄改。

## 特色

- **`hashlib` 風格的物件。** 提供 `update()`、`digest()`、`hexdigest()`、`copy()`，以及 `name`、`digest_size`、`block_size` 屬性。這個類別也可以搭配 `hashlib.file_digest()` 使用。
- **接受任何類位元組物件。** `bytes`、`bytearray`、`memoryview`，以及其他支援緩衝區協定的物件。
- **適合多執行緒。** 雜湊 2048 位元組以上的資料時會釋放 GIL，而且每個物件都有自己的鎖，所以同一個物件可以在執行緒之間共用。也支援 free-threaded（無 GIL）版本的 Python。
- **附型別資訊。** 套件內含型別存根檔。

## 需求

Python 3.13 以上（CPython）。

以下平台提供預先編譯的 wheel，而且都經過測試：

- Linux：x86_64 與 aarch64，glibc 或 musl 皆可
- Windows：x64、x86 與 ARM64
- macOS：x86_64（Intel）與 arm64（Apple 晶片）

其中也包含 Python 3.14 以上的 free-threaded 版本。

如果沒有適用於你的平台或 Python 版本的 wheel，pip 會在安裝時編譯擴充模組，這時需要 C 編譯器：

- Windows：Microsoft C++ Build Tools
- Linux：GCC 與 Python 開發標頭檔（例如 `python3-dev`）
- macOS：Xcode Command Line Tools

上面沒有列出的平台，使用標準的 C 編譯器應該可以運作，但尚未驗證。

## 安裝

```
pip install pyquickxorhash
```

如果要改從 GitHub 安裝開發中的版本，一律會編譯擴充模組：

```
pip install git+https://github.com/OwOb/pyquickxorhash.git
```

## 使用方式

### 雜湊資料

```python
>>> from pyquickxorhash import quickxorhash
>>> h = quickxorhash()
>>> h.update(b"hello ")
>>> h.update(b"world")
>>> h.hexdigest()
'6828031bd8f00610dce10d726b03190000000000'
```

也可以把資料直接傳給建構式：

```python
>>> quickxorhash(b"hello world").hexdigest()
'6828031bd8f00610dce10d726b03190000000000'
```

### 與 OneDrive 的值比對

Microsoft Graph 回傳的雜湊是 base64 字串，所以比對前要用同樣的方式編碼：

```python
>>> import base64
>>> base64.b64encode(h.digest()).decode("ascii")
'aCgDG9jwBhDc4Q1yawMZAAAAAAA='
```

### 雜湊檔案

```python
import base64
import hashlib

from pyquickxorhash import quickxorhash


def onedrive_hash(path):
    """回傳檔案的 QuickXorHash，格式為 Microsoft Graph 使用的 base64 字串。"""
    with open(path, "rb") as f:
        digest = hashlib.file_digest(f, quickxorhash).digest()
    return base64.b64encode(digest).decode("ascii")
```

如果資料是陸續到達的（例如下載途中），對每一段資料呼叫 `update()` 即可：

```python
h = quickxorhash()
with open("report.docx", "rb") as f:
    while chunk := f.read(1024 * 1024):
        h.update(chunk)
```

## API

| 成員 | 說明 |
| --- | --- |
| `quickxorhash(data=b"")` | 建立雜湊物件，可以同時傳入要先雜湊的 `data`。 |
| `update(data, /)` | 加入更多資料。分多次呼叫的結果，與把各段資料接起來一次傳入相同。 |
| `digest()` | 以 20 個位元組的 `bytes` 回傳目前為止所有資料的雜湊值。 |
| `hexdigest()` | 以 40 個十六進位字元的字串回傳同一個值。 |
| `copy()` | 回傳一個狀態相同、彼此獨立的複本。 |
| `name` | `"quickxorhash"` |
| `digest_size` | `20` |
| `block_size` | `160` |

`digest()` 與 `hexdigest()` 不會改變物件，之後仍然可以繼續呼叫 `update()`。

### 與 `hashlib` 相同的行為

- `str` 必須先編碼，直接傳入會引發 `TypeError`。
- 物件無法重設。要重新開始請建立新物件，要從目前的狀態分支請使用 `copy()`。
- 物件不能被繼承，也不能被 pickle。

### 與 `hashlib` 不同之處

- 建構式只接受 `data`，不支援 `hashlib` 建構式的 `usedforsecurity` 與 `string` 參數。
- 這個演算法沒有向 `hashlib` 註冊，所以 `hashlib.new("quickxorhash")` 無法使用，請直接從本套件匯入類別。

## 關於演算法

QuickXorHash 維護一個 160 位元的狀態。每個輸入位元組會被 XOR 到狀態中的某個位元位置，這個位置每處理一個位元組就前進 11 位元，超過 160 位元時繞回開頭。最後，資料的總長度（以位元組計）會以 64 位元小端序整數的形式，XOR 到 20 位元組結果的最後 8 個位元組。

Microsoft 在 [OneDrive 開發人員文件](https://learn.microsoft.com/zh-tw/onedrive/developer/code-snippets/quickxorhash)中說明了這個演算法，並附有 C# 參考實作。

## 執行測試

測試使用 [pytest](https://docs.pytest.org/)，並且是對已安裝的套件執行。在本機的複本中：

```
pip install .
pip install --group test
pytest
```

`--group` 需要 pip 25.1 以上。pip 版本較舊時，請改用 `pip install pytest`。修改 C 程式碼之後，要重新安裝套件。

其中一個測試會雜湊超過 4 GiB 的資料，預設不會執行。要執行它，請使用 `pytest -m slow`。

## 授權

[MIT](LICENSE)。

本實作是 Microsoft OneDrive 開發人員文件中 C# 參考實作的 C 語言移植版（Copyright (c) Microsoft Corporation，MIT 授權）。
