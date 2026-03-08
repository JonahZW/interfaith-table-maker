from collections import defaultdict
from typing import List, Dict, Any, Tuple


def assign_tables(attendees: List[Dict[str, Any]], table_size: int = 10, keep_families: bool = True, seed: int = None, optimize_diversity: bool = True) -> Tuple[List[List[Dict[str, Any]]], List[Dict[str, Any]]]:
    """Assign attendees to tables.

    If optimize_diversity is True, fill tables by preferring families that introduce new congregations to each table.
    Returns (tables, flat_assignments) where tables is list of lists and flat_assignments is list with table numbers.
    """
    # Build family blocks
    families = {}
    if keep_families:
        for a in attendees:
            fid = a['family_id']
            families.setdefault(fid, {
                'members': [],
                'size': 0,
                'congregation': a.get('congregation', 'Unknown'),
            })
            families[fid]['members'].append(a)
            families[fid]['size'] = len(families[fid]['members'])
    else:
        # each attendee is their own family
        for i, a in enumerate(attendees):
            fid = f"ind_{i}"
            families[fid] = {'members': [a], 'size': 1, 'congregation': a.get('congregation', 'Unknown')}

    # group families by congregation
    cong_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for fid, info in families.items():
        cong_map[info['congregation']].append({'id': fid, 'members': info['members'], 'size': info['size']})

    # turn cong_map lists into queues (largest families first per congregation)
    for k in cong_map:
        cong_map[k].sort(key=lambda x: x['size'], reverse=True)

    # prepare tables
    tables: List[List[Dict[str, Any]]] = []
    table_sizes: List[int] = []
    table_cong_sets: List[set] = []

    # Helper to find a family from a congregation that fits into remaining space
    def pop_family_from_cong(cong: str, rem: int):
        lst = cong_map.get(cong, [])
        for i, f in enumerate(lst):
            if f['size'] <= rem:
                return lst.pop(i)
        return None

    # While families remain, create/ fill tables
    remaining_congs = {k: len(v) for k, v in cong_map.items()}
    total_families = sum(len(v) for v in cong_map.values())

    while total_families > 0:
        # open a new table
        cur_table: List[Dict[str, Any]] = []
        cur_size = 0
        cur_congs = set()

        # First pass: try to add one family from as many different congregations as possible
        # Sort congregations by remaining families descending
        cong_order = sorted(remaining_congs.items(), key=lambda x: x[1], reverse=True)
        for cong, _ in cong_order:
            rem = table_size - cur_size
            if rem <= 0:
                break
            if cong in cur_congs:
                continue
            fam = pop_family_from_cong(cong, rem)
            if fam:
                cur_table.extend(fam['members'])
                cur_size += fam['size']
                cur_congs.add(cong)
                remaining_congs[cong] -= 1
                total_families -= 1

        # Second pass: fill remaining space allowing repeat congregations
        if cur_size < table_size:
            # build list of remaining families across congregations
            all_remaining = []
            for cong, lst in cong_map.items():
                for f in lst:
                    all_remaining.append((cong, f))
            # sort by size ascending to fit more families
            all_remaining.sort(key=lambda x: x[1]['size'])
            for cong, f in list(all_remaining):
                rem = table_size - cur_size
                if rem <= 0:
                    break
                # confirm f still present in cong_map
                if f in cong_map.get(cong, []):
                    if f['size'] <= rem:
                        # remove it
                        cong_map[cong].remove(f)
                        cur_table.extend(f['members'])
                        cur_size += f['size']
                        cur_congs.add(cong)
                        remaining_congs[cong] -= 1
                        total_families -= 1

        tables.append(cur_table)
        table_sizes.append(cur_size)
        table_cong_sets.append(cur_congs)

    # build flat assignments
    flat = []
    for ti, table in enumerate(tables, start=1):
        for person in table:
            rec = dict(person)
            rec['table'] = ti
            flat.append(rec)

    return tables, flat


if __name__ == '__main__':
    print('sorter module')
