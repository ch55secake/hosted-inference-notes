"""Read only the three pinned data tables from the RunBugRun v2 SQLite dump."""
from hashlib import file_digest
from pathlib import Path
import sqlite3 as sql
import sys

ARCHIVE = 'c46225277296add83a862e47c0bc0fb18c5d26ef8b6980bd41e5ef737f93896c'
DUMP = '7ba8d1c607e302215604194a8b98ae67591cf18b2380f98c6f242044ed620bc7'
TABLES = {
    'problems':'id problem_id text similar_problems',
    'bugs':"""id buggy_code fixed_code problem_id user_id buggy_submission_id fixed_submission_id
              language label_ids runtime_errors change_count split buggy_main_class fixed_main_class
              created_at updated_at token_count active hunk_count buggy_locs fixed_locs""",
    'tests':'id problem_id test_id input output created_at updated_at origin active',
}


def allow(action, name, func, *_):
    if action == sql.SQLITE_INSERT and name in TABLES:
        return sql.SQLITE_OK
    if action == sql.SQLITE_FUNCTION and func in ('replace','char'):
        return sql.SQLITE_OK
    return sql.SQLITE_DENY


def main(path,source='runbugrun.sql'):
    for name,expected in [('runbugrun.sql.lrz',ARCHIVE),(source,DUMP)]:
        with (path/name).open('rb') as f:
            if file_digest(f,'sha256').hexdigest()!=expected:
                raise ValueError('Wrong file: '+name)
    dest = path/'study.db'
    if dest.exists():
        raise FileExistsError('Use an empty directory for the extracted database')
    db = sql.connect(dest)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('BEGIN')
    for name,cols in TABLES.items():
        db.execute('CREATE TABLE '+name+'('+','.join(cols.split())+')')
    prefixes = tuple(f'INSERT INTO {n} VALUES('.encode() for n in TABLES)
    db.set_authorizer(allow)
    with (path/source).open('rb') as f:
        for line in f:
            if line.startswith(prefixes):
                db.execute(line.decode())
    db.set_authorizer(None)
    for name in TABLES:
        db.execute(f'CREATE INDEX ix_{name} ON {name}(problem_id)')
        print(name, db.execute(f'SELECT count(*) FROM {name}').fetchone())
    db.commit()
    db.close()


if __name__ == '__main__':
    main(Path(sys.argv[1]),*sys.argv[2:])
