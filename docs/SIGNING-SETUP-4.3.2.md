# ثبت کلید امضای ثابت Rubika-Pro

کلید امضا در بستهٔ خصوصی Rubika-Pro-Persistent-Signing-Key.zip قرار دارد. هیچ فایل keystore یا رمز آن در مخزن عمومی ذخیره نمی‌شود.

## روش یک‌باره روی Windows

1. ZIP کلید را در یک پوشهٔ خصوصی Extract کنید.
2. GitHub CLI را نصب کنید: winget install --id GitHub.cli -e
3. در PowerShell وارد GitHub شوید: gh auth login --hostname github.com --web
4. در همان پوشه اجرا کنید: powershell -ExecutionPolicy Bypass -File .\SETUP-GITHUB-SECRETS.ps1

اسکریپت سه Secret را در مخزن mohammadchanel/rubika ثبت می‌کند:
- RUBIKA_PRO_KEYSTORE_BASE64
- RUBIKA_PRO_KEYSTORE_PASSWORD
- RUBIKA_PRO_KEY_PASSWORD

سپس از صفحهٔ Actions گردش‌کار Build Rubika-Pro 4.3.2 را با شاخهٔ rubika-pro-4.3.2 اجرا کنید.

## حفاظت از کلید

فایل Rubika-Pro-Release.jks و فایل Rubika-Pro-Signing-Credentials.txt را خصوصی نگه دارید. آن‌ها را در مخزن عمومی، چت گروهی یا فایل‌های عمومی قرار ندهید. از هر دو یک پشتیبان امن تهیه کنید.

کلید خصوصی نسخهٔ 4.3.1 ذخیره نشده بود، پس برای مهاجرت به کلید دائمی یک بار حذف و نصب مجدد لازم است. پس از مهاجرت، به‌روزرسانی‌های بعدی با همین امضا انجام می‌شوند.
