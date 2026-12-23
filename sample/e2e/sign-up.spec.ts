import { expect, type Page } from '@playwright/test';
import { test } from './fixtures';
import { AUTH, PERSONAS, URLS } from './fixtures/env';
import { e2eEmail } from './fixtures/tasks';
import { below, greeting, TEXT } from './fixtures/ui';

const nameField = (page: Page) => page.getByLabel('Tên', { exact: true });
const emailField = (page: Page) => page.getByLabel('Email', { exact: true });
const passwordField = (page: Page) => page.getByLabel('Mật khẩu', { exact: true });
const submit = (page: Page) => page.getByRole('button', { name: 'Đăng ký', exact: true });

test.describe('Đăng ký @signup @auth @web', () => {
  test.use({ storageState: AUTH.none });

  test(
    'TC-SIGNUP-001: Đăng ký với dữ liệu hợp lệ thì tạo tài khoản, đăng nhập luôn và mở danh sách trống @signup @web',
    {
      annotation: {
        type: 'description',
        description: 'Đăng ký bằng email mới: vào thẳng danh sách trống với đúng người dùng mới, và vẫn đăng nhập sau khi tải lại.',
      },
    },
    async ({ page }) => {
      const email = e2eEmail();
      const user = PERSONAS.newUser;

      await test.step('Mở trang đăng ký', async () => {
        await page.goto(URLS.register);
        await expect(nameField(page)).toBeVisible();
        await expect(emailField(page)).toBeVisible();
        await expect(passwordField(page)).toBeVisible();
        await expect(submit(page)).toBeVisible();
        await expect(page.getByRole('link', { name: 'Đăng nhập', exact: true })).toBeVisible();
      });

      await test.step('Nhập tên, email mới và mật khẩu hợp lệ rồi bấm Đăng ký', async () => {
        await nameField(page).fill(user.name);
        await emailField(page).fill(email);
        await passwordField(page).fill(user.password);
        await submit(page).click();
        await expect(page).toHaveURL(/\/tasks$/);
        await expect(page.getByText(greeting(user.name, email), { exact: true })).toBeVisible();
        await expect(page.getByText(TEXT.emptyAll, { exact: true })).toBeVisible();
      });

      await test.step('Tải lại trang', async () => {
        await page.reload();
        await expect(page).toHaveURL(/\/tasks$/);
      });
    },
  );

  test(
    'TC-SIGNUP-002: Đăng ký với email đã có người dùng khác dùng thì bị từ chối dù khác cách viết hoa thường @signup @seed-only @web',
    {
      annotation: {
        type: 'description',
        description: 'Đăng ký lại email của tài khoản seed nhưng viết in hoa: báo email đã được sử dụng, giữ dữ liệu đã nhập, không tạo tài khoản.',
      },
    },
    async ({ page }) => {
      const email = PERSONAS.anh.email.toUpperCase();

      await test.step('Đăng ký bằng email của người dùng khác nhưng viết in hoa', async () => {
        await page.goto(URLS.register);
        await nameField(page).fill('E2E Trùng');
        await emailField(page).fill(email);
        await passwordField(page).fill(PERSONAS.newUser.password);
        await submit(page).click();

        await expect(page).toHaveURL(/\/register$/);
        // Lỗi này không thuộc một trường nào nên hiện ở đầu form; trên trang chỉ có đúng một thông báo.
        await expect(page.getByRole('alert')).toHaveText('Email này đã được sử dụng');
        await expect(page.getByRole('alert')).toHaveCount(1);
        await expect(nameField(page)).toHaveValue('E2E Trùng');
        await expect(emailField(page)).toHaveValue(email);
        await expect(passwordField(page)).toHaveValue(PERSONAS.newUser.password);
      });

      await test.step('Mở trang danh sách', async () => {
        await page.goto(URLS.tasks);
        await expect(page).toHaveURL(/\/login$/);
      });
    },
  );

  test(
    'TC-SIGNUP-003: Gửi đăng ký với ba trường cùng sai thì mỗi trường hiện đúng lỗi và giữ dữ liệu đã nhập @signup @web',
    {
      annotation: {
        type: 'description',
        description: 'Bỏ trống tên, email sai dạng, mật khẩu quá ngắn: ba lỗi cùng hiện, mỗi lỗi dưới đúng trường; không tạo tài khoản.',
      },
    },
    async ({ page }) => {
      await test.step('Để trống Tên, nhập email sai dạng và mật khẩu ngắn rồi bấm Đăng ký', async () => {
        await page.goto(URLS.register);
        await emailField(page).fill('khong-phai-email');
        await passwordField(page).fill('ngan');
        await submit(page).click();

        await expect(page).toHaveURL(/\/register$/);
        const name = below(nameField(page));
        const email = below(emailField(page));
        const password = below(passwordField(page));
        for (const error of [name, email, password]) await expect(error).toHaveRole('alert');
        await expect(name).toHaveText('Vui lòng nhập tên');
        await expect(email).toHaveText('Email không hợp lệ');
        await expect(password).toHaveText('Mật khẩu phải từ 8 đến 72 ký tự');
        await expect(page.getByRole('alert')).toHaveCount(3);
        await expect(emailField(page)).toHaveValue('khong-phai-email');
        await expect(passwordField(page)).toHaveValue('ngan');
      });

      await test.step('Mở trang danh sách', async () => {
        await page.goto(URLS.tasks);
        await expect(page).toHaveURL(/\/login$/);
      });
    },
  );
});
