# Security

`csvrescue` reads the files you give it, prints a report and, only with `--repair`, writes one new file. It never overwrites a file, makes no network connections, runs no other programs and collects no data.

Reports show cell values. Use `--hide-values` when the data is private and others can read the output, such as in build logs.

Found a vulnerability? Open an issue that says only that you have a security report, without the details, and a maintainer will arrange a private way to share them.
