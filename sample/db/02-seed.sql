-- Đưa dữ liệu về đúng trạng thái seed. Chạy lại được nhiều lần.
-- Tài khoản: anh@example.com / password123 (30 công việc), binh@example.com / password123 (0 công việc).
BEGIN;

TRUNCATE TABLE tasks, users RESTART IDENTITY CASCADE;

INSERT INTO users (id, email, password_hash, name, created_at) VALUES
  (1, 'anh@example.com', '$2b$10$wj1EM1rLy1cOX7jcmD.qvOex63tiv0GaakZQQAbHYqpMT1SzunF4.', 'Anh', now() - interval '60 days'),
  (2, 'binh@example.com', '$2b$10$QXVo/OW9iB6O/m1Jsl6KNeoa3gkMRQ/NJLmma90B3fUPxOPUfBNR2', 'Bình', now() - interval '30 days');

-- Thứ tự tạo tăng dần từ dòng 1 đến dòng 30 (công việc số 30 là mới nhất).
-- Hạn chót tính tương đối so với ngày seed để dữ liệu không lỗi thời.
INSERT INTO tasks (user_id, title, description, due_date, priority, completed, completed_at, created_at) VALUES
  (1, 'Soạn báo cáo tháng', 'Tổng hợp số liệu từ hệ thống bán hàng', CURRENT_DATE + 3, 'high', FALSE, NULL, now() - 30 * interval '1 minute'),
  (1, 'Họp nhóm sprint planning', '', CURRENT_DATE + 1, 'medium', FALSE, NULL, now() - 29 * interval '1 minute'),
  (1, 'Review pull request #142', '', CURRENT_DATE, 'high', FALSE, NULL, now() - 28 * interval '1 minute'),
  (1, 'Cập nhật tài liệu API', '', NULL, 'low', TRUE, now() - 26 * interval '1 minute', now() - 27 * interval '1 minute'),
  (1, 'Sửa lỗi đăng nhập trên mobile', 'Chỉ xảy ra trên iOS khi dùng Apple ID', CURRENT_DATE - 1, 'high', FALSE, NULL, now() - 26 * interval '1 minute'),
  (1, 'Viết test cho module thanh toán', '', CURRENT_DATE + 5, 'medium', FALSE, NULL, now() - 25 * interval '1 minute'),
  (1, 'Deploy bản release 2.4', 'Chạy migration trước, deploy sau 17h', CURRENT_DATE + 2, 'high', FALSE, NULL, now() - 24 * interval '1 minute'),
  (1, 'Dọn dẹp database test', '', NULL, 'low', TRUE, now() - 22 * interval '1 minute', now() - 23 * interval '1 minute'),
  (1, 'Học TypeScript nâng cao', '', CURRENT_DATE + 14, 'low', FALSE, NULL, now() - 22 * interval '1 minute'),
  (1, 'Gửi hóa đơn cho khách ABC', '', CURRENT_DATE, 'medium', TRUE, now() - 20 * interval '1 minute', now() - 21 * interval '1 minute'),
  (1, 'Tối ưu truy vấn dashboard', '', CURRENT_DATE + 7, 'high', FALSE, NULL, now() - 20 * interval '1 minute'),
  (1, 'Viết blog kỹ thuật', '', CURRENT_DATE + 30, 'low', FALSE, NULL, now() - 19 * interval '1 minute'),
  (1, 'Backup dữ liệu tháng trước', '', NULL, 'medium', TRUE, now() - 17 * interval '1 minute', now() - 18 * interval '1 minute'),
  (1, 'Kiểm tra chứng chỉ SSL', '', CURRENT_DATE + 10, 'medium', FALSE, NULL, now() - 17 * interval '1 minute'),
  (1, 'Refactor service xác thực', '', CURRENT_DATE + 4, 'high', FALSE, NULL, now() - 16 * interval '1 minute'),
  (1, 'Chuẩn bị slide thuyết trình', '', CURRENT_DATE + 2, 'medium', FALSE, NULL, now() - 15 * interval '1 minute'),
  (1, 'Phỏng vấn ứng viên frontend', '', CURRENT_DATE + 6, 'high', FALSE, NULL, now() - 14 * interval '1 minute'),
  (1, 'Cập nhật lib dependency', '', CURRENT_DATE + 21, 'low', FALSE, NULL, now() - 13 * interval '1 minute'),
  (1, 'Viết tài liệu onboarding', '', CURRENT_DATE + 9, 'medium', TRUE, now() - 11 * interval '1 minute', now() - 12 * interval '1 minute'),
  (1, 'Tổ chức sinh nhật đội nhóm', '', CURRENT_DATE + 12, 'low', FALSE, NULL, now() - 11 * interval '1 minute'),
  (1, 'Đăng ký khóa học Docker', '', CURRENT_DATE + 25, 'low', FALSE, NULL, now() - 10 * interval '1 minute'),
  (1, 'Kiểm thử chức năng xuất PDF', '', CURRENT_DATE + 3, 'medium', FALSE, NULL, now() - 9 * interval '1 minute'),
  (1, 'Sửa lỗi hiển thị bảng giá', '', CURRENT_DATE - 1, 'high', FALSE, NULL, now() - 8 * interval '1 minute'),
  (1, 'Dọn backlog quý 4', '', CURRENT_DATE + 8, 'medium', TRUE, now() - 6 * interval '1 minute', now() - 7 * interval '1 minute'),
  (1, 'Đề xuất ý tưởng sản phẩm mới', '', CURRENT_DATE + 18, 'low', FALSE, NULL, now() - 6 * interval '1 minute'),
  (1, 'Đồng bộ dữ liệu với CRM', '', CURRENT_DATE + 11, 'medium', FALSE, NULL, now() - 5 * interval '1 minute'),
  (1, 'Rà soát quyền truy cập', '', CURRENT_DATE + 1, 'high', FALSE, NULL, now() - 4 * interval '1 minute'),
  (1, 'Viết kịch bản video giới thiệu', '', CURRENT_DATE + 16, 'low', TRUE, now() - 2 * interval '1 minute', now() - 3 * interval '1 minute'),
  (1, 'Nâng cấp máy chủ staging', '', CURRENT_DATE - 3, 'medium', FALSE, NULL, now() - 2 * interval '1 minute'),
  (1, 'Lên kế hoạch kỳ nghỉ', '', NULL, 'low', FALSE, NULL, now() - 1 * interval '1 minute');

-- Các dòng trên chỉ định id rõ ràng nên sequence chưa tự tăng: đưa về đúng vị trí.
-- Dùng DO để lệnh reset không in gì ra output.
DO $$
BEGIN
  PERFORM setval('users_id_seq', (SELECT MAX(id) FROM users));
  PERFORM setval('tasks_id_seq', (SELECT MAX(id) FROM tasks));
END $$;

COMMIT;
