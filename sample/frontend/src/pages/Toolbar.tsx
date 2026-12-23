import type { ChangeEvent } from "react";
import { PRIORITY_LABEL, SORT_LABEL, STATUS_LABEL } from "../labels";
import type { Priority, SortKey, StatusFilter } from "../types";
import type { FilterPatch, TaskQuery } from "./useTasks";

type Props = {
  query: TaskQuery;
  search: string;
  onSearch: (value: string) => void;
  onFilter: (patch: FilterPatch) => void;
  onCreate: () => void;
};

export function Toolbar({ query, search, onSearch, onFilter, onCreate }: Props) {
  return (
    <div className="toolbar">
      <div className="field">
        <label htmlFor="search">Tìm kiếm</label>
        <input
          id="search"
          type="search"
          placeholder="Tìm theo tiêu đề"
          value={search}
          onChange={(event: ChangeEvent<HTMLInputElement>) => onSearch(event.target.value)}
        />
      </div>

      <div className="field">
        <label htmlFor="filter-status">Trạng thái</label>
        <select
          id="filter-status"
          value={query.status}
          onChange={(event: ChangeEvent<HTMLSelectElement>) =>
            onFilter({ status: event.target.value as StatusFilter })
          }
        >
          {(Object.keys(STATUS_LABEL) as StatusFilter[]).map((value) => (
            <option key={value} value={value}>
              {STATUS_LABEL[value]}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="filter-priority">Ưu tiên</label>
        <select
          id="filter-priority"
          value={query.priority}
          onChange={(event: ChangeEvent<HTMLSelectElement>) =>
            onFilter({ priority: event.target.value as Priority | "all" })
          }
        >
          <option value="all">Tất cả</option>
          {(Object.keys(PRIORITY_LABEL) as Priority[]).map((value) => (
            <option key={value} value={value}>
              {PRIORITY_LABEL[value]}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="sort">Sắp xếp</label>
        <select
          id="sort"
          value={query.sort}
          onChange={(event: ChangeEvent<HTMLSelectElement>) => onFilter({ sort: event.target.value as SortKey })}
        >
          {(Object.keys(SORT_LABEL) as SortKey[]).map((value) => (
            <option key={value} value={value}>
              {SORT_LABEL[value]}
            </option>
          ))}
        </select>
      </div>

      <button className="primary" onClick={onCreate}>
        Thêm công việc
      </button>
    </div>
  );
}
