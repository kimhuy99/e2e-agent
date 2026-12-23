import { expect, type Page } from '@playwright/test';
import { test } from './fixtures';
import { displayDate } from './fixtures/dates';
import { AUTH, SEED } from './fixtures/env';
import { createTask, e2eTitle } from './fixtures/tasks';
import {
  collectRows,
  countText,
  expectPage,
  gotoFirstPage,
  nextPage,
  openTasks,
  prevPage,
  readRows,
  rowTitles,
  taskRow,
  taskRows,
  titleText,
  TEXT,
  type RowView,
} from './fixtures/ui';

const PAGES = 3;
const ROWS_PER_PAGE = 10;
const STRUCK = 'line-through';

const search = (page: Page) => page.getByLabel('Tìm kiếm', { exact: true });
const status = (page: Page) => page.getByLabel('Trạng thái', { exact: true });
const priority = (page: Page) => page.getByLabel('Ưu tiên', { exact: true });
const sort = (page: Page) => page.getByLabel('Sắp xếp', { exact: true });

/** Sang trang 2 rồi trang 3, chờ mỗi trang tải xong. */
async function goToThirdPage(page: Page): Promise<void> {
  await nextPage(page).click();
  await expectPage(page, 2, PAGES);
  await nextPage(page).click();
  await expectPage(page, 3, PAGES);
}

test.describe('Xem, tìm kiếm, lọc, sắp xếp và phân trang danh sách công việc @list @web', () => {
  test.describe('Người dùng có dữ liệu seed', () => {
    test(
      'TC-LIST-001: Công việc chưa hoàn thành có hạn chót trước hôm nay mang nhãn Quá hạn, hạn hôm nay thì không @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Trong 30 công việc seed: đúng ba công việc quá hạn mang nhãn Quá hạn; công việc hạn hôm nay thì không mang nhãn.',
        },
      },
      async ({ page }) => {
        let rows: RowView[] = [];

        await test.step('Mở trang danh sách', async () => {
          await openTasks(page);
          await expect(countText(page)).toHaveText(`${SEED.anhTasks} công việc`);
        });

        await test.step('Xem ba công việc quá hạn trên cả ba trang', async () => {
          rows = await collectRows(page);
          for (const item of SEED.overdue) {
            const row = rows.find((candidate) => candidate.title === item.title);
            expect(row?.overdue, item.title).toBe(true);
            expect(row?.due, item.title).toBe(displayDate(item.dueInDays));
          }
        });

        await test.step('Xem công việc có hạn hôm nay', async () => {
          const row = rows.find((candidate) => candidate.title === SEED.dueToday);
          expect(row?.completed).toBe(false);
          expect(row?.overdue).toBe(false);
          expect(row?.due).toBe(displayDate(0));
        });

        await test.step('Đếm dòng có nhãn Quá hạn trên cả ba trang', async () => {
          expect(rows).toHaveLength(SEED.anhTasks);
          expect(rows.filter((candidate) => candidate.overdue).map((candidate) => candidate.title).sort()).toEqual(
            SEED.overdue.map((item) => item.title).sort(),
          );
        });
      },
    );

    test(
      'TC-LIST-002: Danh sách 30 công việc chia thành 3 trang, mỗi trang 10 dòng, nút chuyển trang vô hiệu ở hai đầu @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Ba trang, mỗi trang mười dòng khác nhau; nút Trang trước vô hiệu ở trang 1, nút Trang sau vô hiệu ở trang cuối.',
        },
      },
      async ({ page }) => {
        let firstPage: string[] = [];
        let secondPage: string[] = [];

        await test.step('Mở trang danh sách', async () => {
          await openTasks(page);
          await expectPage(page, 1, PAGES);
          await expect(taskRows(page)).toHaveCount(ROWS_PER_PAGE);
          await expect(countText(page)).toHaveText(`${SEED.anhTasks} công việc`);
          await expect(prevPage(page)).toBeDisabled();
          await expect(nextPage(page)).toBeEnabled();
          firstPage = await rowTitles(page);
        });

        await test.step('Bấm Trang sau', async () => {
          await nextPage(page).click();
          await expectPage(page, 2, PAGES);
          await expect(taskRows(page)).toHaveCount(ROWS_PER_PAGE);
          secondPage = await rowTitles(page);
          expect(secondPage.filter((title) => firstPage.includes(title))).toEqual([]);
          await expect(prevPage(page)).toBeEnabled();
          await expect(nextPage(page)).toBeEnabled();
        });

        await test.step('Bấm Trang sau lần nữa', async () => {
          await nextPage(page).click();
          await expectPage(page, 3, PAGES);
          await expect(taskRows(page)).toHaveCount(ROWS_PER_PAGE);
          const thirdPage = await rowTitles(page);
          const seen = [...firstPage, ...secondPage];
          expect(thirdPage.filter((title) => seen.includes(title))).toEqual([]);
          await expect(nextPage(page)).toBeDisabled();
        });

        await test.step('Bấm Trang trước', async () => {
          await prevPage(page).click();
          await expectPage(page, 2, PAGES);
          expect(await rowTitles(page)).toEqual(secondPage);
        });
      },
    );

    test(
      'TC-LIST-004: Lọc theo trạng thái và ưu tiên kết hợp với nhau, số công việc tính sau khi lọc @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Đổi lần lượt hai bộ lọc: số công việc và các dòng hiện ra luôn đúng theo hai điều kiện kết hợp.',
        },
      },
      async ({ page }) => {
        await test.step('Chọn Trạng thái là Chưa hoàn thành', async () => {
          await openTasks(page);
          await status(page).selectOption('active');
          await expect(countText(page)).toHaveText(`${SEED.active} công việc`);
          expect((await collectRows(page)).every((row) => !row.completed)).toBe(true);
        });

        await test.step('Chọn thêm Ưu tiên là Thấp', async () => {
          await priority(page).selectOption('low');
          await expect(countText(page)).toHaveText(`${SEED.activeLow} công việc`);
          expect((await collectRows(page)).map((row) => row.priority)).toEqual(Array(SEED.activeLow).fill(TEXT.priority.low));
        });

        await test.step('Chọn Trạng thái là Đã hoàn thành, giữ Ưu tiên là Thấp', async () => {
          await status(page).selectOption('done');
          await expect(countText(page)).toHaveText(`${SEED.doneLow} công việc`);
          await expect(taskRows(page)).toHaveCount(SEED.doneLow);
          for (const row of await readRows(page)) {
            expect(row.completed).toBe(true);
            await expect(titleText(page, row.title)).toHaveCSS('text-decoration-line', STRUCK);
          }
        });

        await test.step('Chọn Ưu tiên là Cao, giữ Trạng thái là Đã hoàn thành', async () => {
          await priority(page).selectOption('high');
          await expect(countText(page)).toHaveText('0 công việc');
          await expect(page.getByText(TEXT.emptyFiltered, { exact: true })).toBeVisible();
        });

        await test.step('Chọn Ưu tiên là Tất cả, giữ Trạng thái là Đã hoàn thành', async () => {
          await priority(page).selectOption('all');
          await expect(countText(page)).toHaveText(`${SEED.done} công việc`);
        });
      },
    );

    test(
      'TC-LIST-005: Sắp xếp Mới nhất đưa công việc mới nhất lên đầu và Cũ nhất đưa công việc cũ nhất lên đầu @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Mặc định là Mới nhất: công việc mới nhất ở dòng đầu, cũ nhất ở dòng cuối; đổi sang Cũ nhất thì ngược lại.',
        },
      },
      async ({ page }) => {
        await test.step('Mở trang danh sách', async () => {
          await openTasks(page);
          await expect(sort(page)).toHaveValue('newest');
          await expect(taskRows(page).first()).toContainText(SEED.newest);
        });

        await test.step('Bấm Trang sau hai lần', async () => {
          await goToThirdPage(page);
          await expect(taskRows(page).last()).toContainText(SEED.oldest);
        });

        await test.step('Về trang 1 rồi chọn Sắp xếp là Cũ nhất', async () => {
          await gotoFirstPage(page);
          await sort(page).selectOption('oldest');
          await expect(taskRows(page).first()).toContainText(SEED.oldest);
          await expectPage(page, 1, PAGES);
        });

        await test.step('Bấm Trang sau hai lần', async () => {
          await goToThirdPage(page);
          await expect(taskRows(page).last()).toContainText(SEED.newest);
        });
      },
    );

    test(
      'TC-LIST-006: Sắp xếp Hạn chót đưa hạn gần nhất lên trước và công việc không có hạn xuống cuối @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Sắp theo hạn chót: hạn gần nhất lên đầu, ngày tăng dần, và bốn công việc không có hạn chót nằm ở cuối.',
        },
      },
      async ({ page }) => {
        const nearest = SEED.overdue[SEED.overdue.length - 1];
        const nextTwo = SEED.overdue.slice(0, 2).map((item) => item.title).sort();
        let all: RowView[] = [];

        await test.step('Chọn Sắp xếp là Hạn chót', async () => {
          await openTasks(page);
          await sort(page).selectOption('due');
          await expect(taskRows(page).first()).toContainText(nearest.title);
          const top = await rowTitles(page);
          expect(top.slice(1, 3).sort()).toEqual(nextTwo);
        });

        await test.step('Xem hạn chót của các dòng trên cả ba trang', async () => {
          all = await collectRows(page);
          const dues = all.flatMap((row) => (row.due === null ? [] : [row.due]));
          expect(dues).toHaveLength(SEED.withDueDate);
          const sortable = dues.map((due) => due.slice(6) + due.slice(3, 5) + due.slice(0, 2)); // YYYYMMDD
          expect(sortable).toEqual([...sortable].sort());
        });

        await test.step('Xem trang cuối', async () => {
          const lastPage = all.slice(-ROWS_PER_PAGE);
          expect(lastPage.slice(0, 6).map((row) => row.due !== null)).toEqual(Array(6).fill(true));
          expect(lastPage.slice(6).map((row) => row.due)).toEqual(Array(4).fill(null));
        });
      },
    );

    test(
      'TC-LIST-007: Sắp xếp Ưu tiên xếp Cao, rồi Vừa, rồi Thấp @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Sắp theo ưu tiên: chín dòng Cao, rồi mười một dòng Vừa, rồi mười dòng Thấp.',
        },
      },
      async ({ page }) => {
        const labels = async () => (await readRows(page)).map((row) => row.priority);

        await test.step('Chọn Sắp xếp là Ưu tiên', async () => {
          await openTasks(page);
          await sort(page).selectOption('priority');
          await expect(taskRows(page).first()).toContainText(TEXT.priority.high);
          const current = await labels();
          expect(current.slice(0, SEED.priority.high)).toEqual(Array(SEED.priority.high).fill(TEXT.priority.high));
          expect(current[SEED.priority.high]).toBe(TEXT.priority.medium);
        });

        await test.step('Bấm Trang sau', async () => {
          await nextPage(page).click();
          await expectPage(page, 2, PAGES);
          const current = await labels();
          expect(current).toHaveLength(ROWS_PER_PAGE);
          expect(current.every((label) => label === TEXT.priority.medium)).toBe(true);
        });

        await test.step('Bấm Trang sau lần nữa', async () => {
          await nextPage(page).click();
          await expectPage(page, 3, PAGES);
          const current = await labels();
          expect(current).toHaveLength(ROWS_PER_PAGE);
          expect(current.every((label) => label === TEXT.priority.low)).toBe(true);
        });
      },
    );

    test(
      'TC-LIST-008: Đang ở trang sau thì đổi lọc, sắp xếp hay tìm kiếm thì danh sách về trang 1 @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Đang ở trang 3: đổi trạng thái, đổi cách sắp xếp, hoặc gõ từ khoá tìm kiếm đều đưa danh sách về trang 1.',
        },
      },
      async ({ page }) => {
        await test.step('Bấm Trang sau hai lần', async () => {
          await openTasks(page);
          await goToThirdPage(page);
        });

        await test.step('Chọn Trạng thái là Chưa hoàn thành', async () => {
          await status(page).selectOption('active');
          await expectPage(page, 1, PAGES);
          await expect(countText(page)).toHaveText(`${SEED.active} công việc`);
        });

        await test.step('Bấm Trang sau hai lần', async () => {
          await goToThirdPage(page);
        });

        await test.step('Chọn Sắp xếp là Cũ nhất', async () => {
          await sort(page).selectOption('oldest');
          await expectPage(page, 1, PAGES);
          await expect(countText(page)).toHaveText(`${SEED.active} công việc`);
        });

        await test.step('Bấm Trang sau', async () => {
          await nextPage(page).click();
          await expectPage(page, 2, PAGES);
        });

        await test.step('Gõ vào Tìm kiếm chuỗi ng', async () => {
          await search(page).fill('ng');
          await expectPage(page, 1, 2);
          // Bộ lọc Chưa hoàn thành của bước 2 vẫn đang bật.
          await expect(countText(page)).toHaveText(`${SEED.titlesContaining.ngActive} công việc`);
        });
      },
    );
  });

  test.describe('Người dùng danh sách trống', () => {
    test.use({ storageState: AUTH.binh });

    test(
      'TC-LIST-003: Tìm kiếm khớp chuỗi con trong tiêu đề và không phân biệt hoa thường @list @seed-only @web',
      {
        annotation: {
          type: 'description',
          description: 'Gõ một đoạn của tiêu đề bằng chữ thường: chỉ ra đúng công việc đó; từ khoá không khớp thì danh sách rỗng.',
        },
      },
      async ({ page, api }) => {
        const match = e2eTitle('Tìm KIẾM một');
        const other = e2eTitle('việc khác');
        await createTask(api, { title: match });
        await createTask(api, { title: other });

        await test.step('Mở trang danh sách', async () => {
          await openTasks(page);
          await expect(taskRow(page, match)).toBeVisible();
          await expect(taskRow(page, other)).toBeVisible();
          await expect(taskRows(page)).toHaveCount(2);
          await expect(countText(page)).toHaveText('2 công việc');
        });

        await test.step('Gõ vào Tìm kiếm chữ thường của một đoạn trong tiêu đề công việc thứ nhất', async () => {
          await search(page).fill('tìm kiếm một');
          await expect(taskRows(page)).toHaveCount(1);
          await expect(taskRow(page, match)).toBeVisible();
          await expect(countText(page)).toHaveText('1 công việc');
        });

        await test.step('Xoá hết từ khoá trong ô Tìm kiếm', async () => {
          await search(page).fill('');
          await expect(taskRows(page)).toHaveCount(2);
          await expect(countText(page)).toHaveText('2 công việc');
        });

        await test.step('Gõ vào Tìm kiếm một chuỗi không có trong tiêu đề nào', async () => {
          await search(page).fill('khong-co-chu-nay');
          await expect(taskRows(page)).toHaveCount(0);
          await expect(page.getByText(TEXT.emptyFiltered, { exact: true })).toBeVisible();
          await expect(countText(page)).toHaveText('0 công việc');
        });
      },
    );
  });
});
