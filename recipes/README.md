# Công thức (Recipe YAML)

Mỗi file `<id>.yaml` ở đây định nghĩa một loại video: các ô nhập liệu (web app sinh form từ đây) và các bước gọi trạm theo thứ tự. Bộ chạy nằm ở `app/xvai/pipeline/runner.py`.

Khóa bắt buộc: `id` (chỉ `a-z`, `0-9`, `_`, trùng tên file), `title`, `steps` (ít nhất một bước). Mỗi bước: `use` (tên trạm), tùy chọn `with` (tham số), `when` (điều kiện), `id` (khi một trạm dùng hai lần).

Biến dùng được trong `with` và `when`: `${inputs.<ô>}`, `${steps.<id bước>.<khóa>}`. Kiểu ô: `text`, `textarea`, `number` (`min`, `max`), `checkbox`, `select` (`options`), `files`.
