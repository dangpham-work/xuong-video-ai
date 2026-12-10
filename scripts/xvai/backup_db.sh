#!/usr/bin/env bash
# Sao lưu Postgres của Xưởng Video AI (tài khoản, ví, sổ credit, giao dịch).
# Chạy trên máy chủ, trong thư mục repo. Đặt lịch hằng ngày bằng cron, ví dụ 3 giờ sáng:
#   0 3 * * * cd /opt/xvai && ./scripts/xvai/backup_db.sh >> backups/backup.log 2>&1
# Giữ KEEP_DAYS ngày gần nhất (mặc định 14). Nên chép thư mục backups/ sang nơi khác (ổ ngoài, kho S3).
set -euo pipefail
KEEP_DAYS="${KEEP_DAYS:-14}"
OUT_DIR="${OUT_DIR:-backups}"
mkdir -p "$OUT_DIR"
file="$OUT_DIR/xvai-$(date +%Y%m%d-%H%M%S).sql.gz"
docker compose exec -T postgres pg_dump -U xvai -d xvai --no-owner | gzip > "$file.part"
mv "$file.part" "$file"
find "$OUT_DIR" -name 'xvai-*.sql.gz' -mtime +"$KEEP_DAYS" -delete
echo "$(date -Is) đã sao lưu $file ($(du -h "$file" | cut -f1))"
