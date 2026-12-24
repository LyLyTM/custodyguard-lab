# custodyguard-lab

Mô hình đồ chơi **chính xác tuyệt đối** (toàn bộ số là `fractions.Fraction`,
thư viện chuẩn thuần) của agent robot hợp thành có contract/admission guard:
quyền chủ động (agency) ở tầng trên, trách nhiệm vật lý (accountability) ở
tầng dưới — lấy cảm hứng từ abstract của arXiv:2612.36158 —
*LongRua-Mech: Agency Above, Accountability Below for Compositional
Robot-Use Agents* (Dongping Liu, Wei Xiong, Chao Hua, Fei Huang,
nộp 22/12/2026).

> Chỉ đọc abstract. Repo này **không** tái lập runtime, fixture hay số liệu
> của tác giả (RoboDojo-Sim 90,43 Score / 88,27% SR, ablation +30,54pp,
> optional hơn mandatory +25,83pp, selective hơn strict +12,55pp,
> blind-release refusal 200/200 đều là khẳng định của tác giả, chưa tái
> lập). Nó tự định nghĩa một mô hình nhỏ mà mọi đại lượng đều tính exact,
> để soi cơ chế: guard mua gì, trả giá gì, và khi nào nó tự làm hại.

## Mô hình

- **Bằng chứng ba trị strong-Kleene** `F < U < T`: AND = min, OR = max,
  NOT lật F↔T giữ U. Điều kiện tiên quyết hợp thành là AND của `k` bằng
  chứng thành phần.
- **Sổ custody** `EMPTY → HOLDING → PLACED` kèm phiên bản chuyển động
  (motion version): bằng chứng gắn với phiên bản lúc quan sát, cũ đi khi
  robot chuyển động tiếp (mỗi chuyển động vật trượt với xác suất `slip`).
- **Admission thả vật A(s)**: `none`/`advisory` luôn cho thả (advisory chỉ
  cảnh báo), `strict` chỉ thả khi bằng chứng T, `selective` thả thêm khi
  U nhưng hình học đỡ rủi ro thấp và bằng chứng còn tươi.
- **Một vòng episode**: gắp (chắc với xác suất `p`, rỗng nếu không) →
  quan sát bằng chứng qua kênh nhiễu (chắc→T với `sens`, rỗng→F với
  `detect`, còn lại U; có thể có false-T) → planner đề xuất thả →
  admission quyết. Bị từ chối thì abort / quan sát lại / gắp lại, tối đa
  `R` lần thử lại. Census toàn bộ chuỗi hành động, định tuyến
  optional/mandatory, và census hoán vị metadata đều liệt kê exact.

## Phát hiện chính (số exact, xem `benchmarks/bench.py`)

1. **Advisory = không guard, selective mua thành công bằng blind release.**
   `p=4/5, sens=9/10, detect=4/5`: none và advisory giống hệt nhau
   (thành công 80,00%, thả mù 20,00%; advisory chỉ thêm cảnh báo 28,00%).
   Strict: thành công 72,00%, thả mù **0**, từ chối 28,00%. Selective ở
   hình học rủi ro thấp lấy lại trọn thành công 80,00% nhưng thả mù
   4,00% — đúng 1/5 mức không guard, từ chối còn 16,00% (toàn bộ là F).
   Và strict chỉ sạch khi kênh bằng chứng không nói dối T: false-T 1/10
   phá vỡ bất biến, thả mù 2,00% — guard mạnh đúng bằng độ trung thực
   của bằng chứng T.
2. **Hợp thành giết strict theo hàm mũ, selective là van xả có ngân sách
   U.** Mỗi điều kiện tiên quyết T=4/5, U=3/20, F=1/20: AND=T sụp
   80,00% (k=1) → 16,78% (k=8), trong khi AND=U phình tới 49,56% —
   phần lớn "thất bại" của strict là chưa biết, không phải sai. Cho phép
   tối đa 1 U nâng admission k=8 lên 41,94%, tối đa 2 U lên 58,46%;
   nhưng AND=F cũng lớn 5,00%→33,66% nên không ngân sách U nào cứu
   được khi F thật sự tích lũy.
3. **Guard không chỉ chặn lỗi — nó hoàn thành nhiều việc hơn.** Census
   toàn bộ 4.096 chuỗi 6 hành động: không guard, 60,33% chuỗi chứa thả
   mù và chỉ 1.351 chuỗi kết thúc đã đặt hợp lệ; có sổ custody từ chối
   hành động phi pháp (11.247 lần từ chối, vi phạm thực thi 0) thì
   **1.909** chuỗi hoàn thành — từ chối giữ nguyên trạng thái custody
   nên chuỗi tự sửa được, còn thực thi mù phá trạng thái vĩnh viễn.
   Số chuỗi sạch hoàn toàn bằng nhau (57): guard không phạt đường đúng.
4. **Bằng chứng T cũ đi theo cấp số nhân và sớm thành tung đồng xu.**
   Trượt 1/10 mỗi chuyển động: P(còn chắc | T cách đây `age` chuyển
   động) = (9/10)^age — 59,05% ở age=5, **47,83% ở age=7**. Chính sách
   hết hạn `tau` (quá hạn thì quan sát lại): tau=3 cho thành công
   61,33%/thả mù 2,90%/0,70 lần sense; tin T vô hạn thành công 65,13%
   nhưng thả mù 34,87%. Motion-versioning biến "cũ" thành đại lượng đo
   được thay vì cảm tính.
5. **Optional routing thắng mandatory đúng khi template là nút thắt —
   và thua về an toàn theo tỉ lệ bypass.** Nửa nhiệm vụ đa trục mà
   template chỉ làm được 1/5: optional (bypass 1/10) thành công 72,80%
   thả mù 2,00%, mandatory 43,20%/0. Nhưng bypass 9/10 thì optional
   thả mù 18,00% — gần như không guard. Khi template gần đủ năng lực
   (đa trục 1/10, template 4/5) mandatory 70,56%/0 gần ngang optional
   72,80% mà sạch mù: khoảng cách optional–mandatory đo độ thiếu năng
   lực của template, không đo chất lượng guard.
6. **Hai đòn bẩy nhân nhau, không cộng.** Tỉ lệ đề xuất không an toàn
   `a` (agency trên) × tỉ lệ guard bắt `c` (accountability dưới):
   dư lượng thực thi không an toàn đúng `a(1−c)`. Giảm nửa `a` và nâng
   `c` 1/2→3/4 cho cùng một nửa dư lượng; nhưng khi `c=99/100`, giảm
   `a` 2/5→1/20 chỉ mua 0,40%→0,05% — đòn bẩy còn lại nằm ở phía chưa
   bão hòa, và không phía nào một mình chạm được 0 trừ khi hoàn hảo.
7. **Noninterference metadata là tính chất kiểm chứng được bằng census,
   không phải lời hứa.** Guard allowlist (chỉ đọc bằng chứng + custody):
   hoán vị metadata lật quyết định 0/108 cặp. Guard rò metadata (U được
   thả khi metadata lẻ): lật 8/108 = 7,41% và admission phình 4/36→6/36
   — cùng một bằng chứng vật lý, quyết định khác nhau chỉ vì trường dữ
   liệu không liên quan.
8. **Phục hồi sau từ chối mới là nơi strict thắng selective.** 3 lần thử
   lại: quan sát lại không sửa được gắp rỗng (strict chạm trần đúng
   `p=80%`, 79,99%, thả mù 0), nhưng **gắp lại** biến từ chối thành
   thành công: strict 99,39% thả mù 0 trong 1,380 vòng kỳ vọng, trong
   khi selective+gắp lại chỉ 95,18% và thả mù 4,76% — selective thắng ở
   một vòng (80,00% so 72,00%) nhưng thua khi có phục hồi, vì nó tiêu
   ngân sách an toàn vào những lần thả mà vòng sau đã sửa được miễn phí.
   Đây là cơ chế exact đứng sau khoảng selective–strict mà abstract báo
   cáo: khoảng đó phụ thuộc vòng phục hồi có tồn tại hay không.

## Chạy

```bash
python3 -m unittest discover -s tests   # 26 test
python3 -m benchmarks.bench             # 8 bảng
```

## English summary

Exact (`Fraction`-only, stdlib-only) toy model of contract-governed
compositional robot-use agents, inspired by the abstract of
arXiv:2612.36158 (LongRua-Mech); the authors' runtime and numbers are
not reproduced. Strong-Kleene three-valued evidence (F<U<T), a custody
ledger (EMPTY/HOLDING/PLACED) with motion-versioned evidence staleness,
and strict/selective/advisory release admission. Findings: advisory
equals no guard; selective buys back full one-round success at 1/5 the
blind-release rate, and strict is only as clean as the evidence
channel's false-T rate; Kleene composition collapses strict admission
exponentially (80%→16.78% at k=8) while most failures are U, not F;
the custody guard completes *more* action sequences than no guard
(1909 vs 1351 of 4096) because refusals preserve state; stale T decays
as (1-slip)^age and crosses 50% at age 7 for slip=1/10; optional
routing beats mandatory templates exactly when the template lacks
capability, at blind-release cost proportional to bypass; residual
unsafe execution is exactly a(1-c) in agency/accountability levers;
metadata noninterference is census-checkable (0 vs 7.41% decision
flips); and with re-grasp recovery strict dominates selective
(99.39% success, zero blind) even though selective wins a single round.

## Giấy phép

MIT — xem `LICENSE`.
