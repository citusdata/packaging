%global pgmajorversion 11
%global pgpackageversion 11
%global pginstdir /usr/pgsql-%{pgpackageversion}
%global sname citus
%global debug_package %{nil}

Summary:	PostgreSQL-based distributed RDBMS
Name:		%{sname}%{?pkginfix}_%{pgmajorversion}
Provides:	%{sname}_%{pgmajorversion}
Conflicts:	%{sname}_%{pgmajorversion}
Version:	15.0.0.citus
Release:	2%{dist}
License:	AGPLv3
Group:		Applications/Databases
Source0:	https://github.com/citusdata/citus/archive/v15.0.0.tar.gz
URL:		https://github.com/citusdata/citus
BuildRequires:	postgresql%{pgmajorversion}-devel libcurl-devel
Requires:	postgresql%{pgmajorversion}-server
BuildRoot:	%{_tmppath}/%{name}-%{version}-%{release}-root-%(%{__id_u} -n)

%description
Citus horizontally scales PostgreSQL across commodity servers
using sharding and replication. Its query engine parallelizes
incoming SQL queries across these servers to enable real-time
responses on large datasets.

Citus extends the underlying database rather than forking it,
which gives developers and enterprises the power and familiarity
of a traditional relational database. As an extension, Citus
supports new PostgreSQL releases, allowing users to benefit from
new features while maintaining compatibility with existing
PostgreSQL tools. Note that Citus supports many (but not all) SQL
commands.

%prep
%setup -q -n %{sname}-%{version}

%build

currentgccver="$(gcc -dumpversion)"
requiredgccver="4.8.2"
if [ "$(printf '%s\n' "$requiredgccver" "$currentgccver" | sort -V | head -n1)" != "$requiredgccver" ]; then
    echo ERROR: At least GCC version "$requiredgccver" is needed to build with security flags
    exit 1
fi

%configure PG_CONFIG=%{pginstdir}/bin/pg_config --with-extra-version="%{?conf_extra_version}" --with-security-flags CC=$(command -v gcc)
make %{?_smp_mflags}

%install
%make_install
%{__make} -C src/backend/columnar install-downgrades DESTDIR=%{buildroot}
%{__make} -C src/backend/distributed install-downgrades DESTDIR=%{buildroot}
# Install documentation with a better name:
%{__mkdir} -p %{buildroot}%{pginstdir}/doc/extension
%{__cp} README.md %{buildroot}%{pginstdir}/doc/extension/README-%{sname}.md
%{__cp} NOTICE %{buildroot}%{pginstdir}/doc/extension/NOTICE-%{sname}
# Set paths to be packaged other than LICENSE, README & CHANGELOG.md
echo %{pginstdir}/include/server/citus_*.h >> installation_files.list
echo %{pginstdir}/include/server/distributed/*.h >> installation_files.list
echo %{pginstdir}/lib/%{sname}.so >> installation_files.list
[[ -f %{buildroot}%{pginstdir}/lib/citus_columnar.so ]] && echo %{pginstdir}/lib/citus_columnar.so >> installation_files.list
[[ -f %{buildroot}%{pginstdir}/lib/citus_decoders/pgoutput.so ]] && echo %{pginstdir}/lib/citus_decoders/pgoutput.so >> installation_files.list
[[ -f %{buildroot}%{pginstdir}/lib/citus_decoders/wal2json.so ]] && echo %{pginstdir}/lib/citus_decoders/wal2json.so >> installation_files.list
[[ -f %{buildroot}%{pginstdir}/lib/citus_pgoutput.so ]] && echo %{pginstdir}/lib/citus_pgoutput.so >> installation_files.list
[[ -f %{buildroot}%{pginstdir}/lib/citus_wal2json.so ]] && echo %{pginstdir}/lib/citus_wal2json.so >> installation_files.list
echo %{pginstdir}/share/extension/%{sname}-*.sql >> installation_files.list
echo %{pginstdir}/share/extension/%{sname}.control >> installation_files.list
# Since files below may be non-existent in some versions, ignoring the error in case of file absence
[[ -f %{buildroot}%{pginstdir}/share/extension/citus_columnar.control ]] && echo %{pginstdir}/share/extension/citus_columnar.control >> installation_files.list
columnar_sql_files=(`find %{buildroot}%{pginstdir}/share/extension -maxdepth 1 -name "columnar-*.sql"`)
if [ ${#columnar_sql_files[@]} -gt 0 ]; then
    echo %{pginstdir}/share/extension/columnar-*.sql >> installation_files.list
fi

citus_columnar_sql_files=(`find %{buildroot}%{pginstdir}/share/extension -maxdepth 1 -name "citus_columnar-*.sql"`)
if [ ${#citus_columnar_sql_files[@]} -gt 0 ]; then
    echo %{pginstdir}/share/extension/citus_columnar-*.sql >> installation_files.list
fi

[[ -f %{buildroot}%{pginstdir}/bin/pg_send_cancellation ]] && echo %{pginstdir}/bin/pg_send_cancellation >> installation_files.list
%ifarch ppc64 ppc64le
%else
    %if 0%{?rhel} && 0%{?rhel} <= 6
    %else
        echo %{pginstdir}/lib/bitcode/%{sname}/*.bc >> installation_files.list
        echo %{pginstdir}/lib/bitcode/%{sname}*.bc >> installation_files.list
        echo %{pginstdir}/lib/bitcode/%{sname}/*/*.bc >> installation_files.list

        # Columnar does not exist in Citus versions < 10.0
        # At this point, we don't have %{pginstdir},
        # so first check build directory for columnar.
        [[ -d %{buildroot}%{pginstdir}/lib/bitcode/columnar/ ]] && echo %{pginstdir}/lib/bitcode/columnar/*.bc >> installation_files.list
        [[ -d %{buildroot}%{pginstdir}/lib/bitcode/citus_columnar/ ]] && echo %{pginstdir}/lib/bitcode/citus_columnar/*.bc >> installation_files.list
        [[ -d %{buildroot}%{pginstdir}/lib/bitcode/citus_columnar/safeclib ]] && echo %{pginstdir}/lib/bitcode/citus_columnar/safeclib/*.bc >> installation_files.list
        [[ -d %{buildroot}%{pginstdir}/lib/bitcode/citus_pgoutput ]] && echo %{pginstdir}/lib/bitcode/citus_pgoutput/*.bc >> installation_files.list
        [[ -d %{buildroot}%{pginstdir}/lib/bitcode/citus_wal2json ]] && echo %{pginstdir}/lib/bitcode/citus_wal2json/*.bc >> installation_files.list
    %endif
%endif

%clean
%{__rm} -rf %{buildroot}

%files -f installation_files.list
%files
%defattr(-,root,root,-)
%doc CHANGELOG.md
%if 0%{?rhel} && 0%{?rhel} <= 6
%doc LICENSE
%else
%license LICENSE
%endif
%doc %{pginstdir}/doc/extension/README-%{sname}.md
%doc %{pginstdir}/doc/extension/NOTICE-%{sname}

%changelog
* Mon Dec 07 2026 - ibrahim halatci <ihalatci@microsoft.com> 15.0.0.citus-2
- Include SQL update-path scripts for upgrades from Citus 14.4

* Fri Dec 04 2026 - ibrahim halatci <ihalatci@microsoft.com> 15.0.0.citus-1
- Official 15.0.0 release of Citus with PostgreSQL 19 support

* Fri Dec 04 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.4.1.citus-1
- Official 14.4.1 release of Citus

* Thu Dec 03 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.4.0.citus-1
- Official 14.4.0 release of Citus

* Thu Dec 03 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 13.6.0.citus-1
- Official 13.6.0 release of Citus

* Fri Oct 23 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.3.0.citus-1
- Official 14.3.0 release of Citus

* Thu Aug 06 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 13.4.0.citus-1
- Official 13.4.0 release of Citus

* Thu Aug 06 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.2.0.citus-1
- Official 14.2.0 release of Citus

* Tue Aug 04 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 12.1.14.citus-1
- Official 12.1.14 release of Citus

* Wed Jul 01 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 12.1.13.citus-1
- Official 12.1.13 release of Citus

* Fri May 15 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 13.3.0.citus-1
- Official 13.3.0 release of Citus

* Fri May 15 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.1.0.citus-1
- Official 14.1.0 release of Citus

* Wed Apr 22 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 13.2.2.citus-1
- Official 13.2.2 release of Citus

* Tue Apr 21 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.0.1.citus-1
- Official 14.0.1 release of Citus

* Thu Mar 12 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 13.2.1.citus-1
- Official 13.2.1 release of Citus

* Tue Feb 10 2026 - Ibrahim Halatci <ihalatci@microsoft.com> 14.0.0.citus-1
- Official 14.0.0 release of Citus

* Fri Aug 29 2025 - Ibrahim Halatci <ihalatci@microsoft.com> 13.2.0.citus-1
- Official 13.2.0 release of Citus

* Mon Jun 02 2025 - Alper Kocatas <alperkocatas@gmail.com> 13.1.0.citus-1
- Official 13.1.0 release of Citus

* Fri May 30 2025 - Mehmet YILMAZ <mehmetyilmaz@microsoft.com> 13.0.4.citus-1
- Official 13.0.4 release of Citus

* Fri May 30 2025 - Mehmet YILMAZ <mehmetyilmaz@microsoft.com> 12.1.8.citus-1
- Official 12.1.8 release of Citus

* Fri Mar 21 2025 - Ibrahim Halatci <ihalatci@microsoft.com> 13.0.3.citus-1
- Citus 13.0.3 release

* Thu Mar 13 2025 - Ibrahim Halatci <ihalatci@microsoft.com> 13.0.2.citus-1
- Official 13.0.2 release of Citus

* Tue Feb 04 2025 - Mehmet Yilmaz <mehmetyilmaz@microsoft.com> 13.0.1.citus-1
- Official 13.0.1 release of Citus

* Thu Jan 23 2025 - Mehmet Yilmaz <mehmetyilmaz@microsoft.com> 13.0.0.citus-1
- Official 13.0.0 release of Citus

* Tue Nov 26 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.1.6.citus-1
- Official 12.1.6 release of Citus

* Thu Jul 18 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.1.5.citus-1
- Official 12.1.5 release of Citus

* Thu Jun 06 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.1.4.citus-1
- Official 12.1.4 release of Citus

* Wed Apr 24 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.1.3.citus-1
- Official 12.1.3 release of Citus

* Fri Feb 16 2024 - Gurkan Indibay <gindibay@microsoft.com> 11.0.10.citus-1
- Official 11.0.10 release of Citus

* Wed Feb 14 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.1.2.citus-1
- Official 12.1.2 release of Citus

* Wed Feb 14 2024 - Gurkan Indibay <gindibay@microsoft.com> 12.0.1.citus-1
- Official 12.0.1 release of Citus

* Wed Feb 14 2024 - Gurkan Indibay <gindibay@microsoft.com> 11.3.1.citus-1
- Official 11.3.1 release of Citus

* Wed Feb 14 2024 - Gurkan Indibay <gindibay@microsoft.com> 11.2.2.citus-1
- Official 11.2.2 release of Citus

* Wed Feb 14 2024 - Gurkan Indibay <gindibay@microsoft.com> 11.1.7.citus-1
- Official 11.1.7 release of Citus

* Tue Nov 14 2023 - Gurkan Indibay <gindibay@microsoft.com> 12.1.1.citus-1
- Official 12.1.1 release of Citus

* Wed Sep 20 2023 - Gurkan Indibay <gindibay@microsoft.com> 12.1.0.citus-1
- Official 12.1.0 release of Citus

* Mon Jul 17 2023 - Gurkan Indibay <gindibay@microsoft.com> 12.0.0.citus-1
- Official 12.0.0 release of Citus

* Tue May 02 2023 - Gurkan Indibay <gindibay@microsoft.com> 11.3.0.citus-1
- Official 11.3.0 release of Citus

* Wed Apr 26 2023 - Gurkan Indibay <gindibay@microsoft.com> 10.1.6.citus-1
- Official 10.1.6 release of Citus

* Wed Apr 26 2023 - Gurkan Indibay <gindibay@microsoft.com> 9.5.12.citus-1
- Official 9.5.12 release of Citus

* Wed Apr 26 2023 - Gurkan Indibay <gindibay@microsoft.com> 10.0.8.citus-1
- Official 10.0.8 release of Citus

* Wed Apr 26 2023 - Gurkan Indibay <gindibay@microsoft.com> 10.2.9.citus-1
- Official 10.2.9 release of Citus

* Wed Apr 26 2023 - Gurkan Indibay <gindibay@microsoft.com> 11.0.8.citus-1
- Official 11.0.8 release of Citus

* Tue Apr 25 2023 - Gurkan Indibay <gindibay@microsoft.com> 11.1.6.citus-1
- Official 11.1.6 release of Citus

* Tue Apr 25 2023 - Gurkan Indibay <gindibay@microsoft.com> 11.2.1.citus-1
- Official 11.2.1 release of Citus

* Fri Feb 03 2023 - Gurkan Indibay <gindibay@microsoft.com> 11.2.0.citus-1
- Official 11.2.0 release of Citus

* Tue Dec 20 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.1.5.citus-1
- Official 11.1.5 release of Citus

* Tue Nov 08 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.7.citus-1
- Official 11.0.7 release of Citus

* Mon Oct 24 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.1.4.citus-1
- Official 11.1.4 release of Citus

* Fri Oct 14 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.1.3.citus-1
- Official 11.1.3 release of Citus

* Fri Sep 30 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.1.2.citus-1
- Official 11.1.2 release of Citus

* Fri Sep 16 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.1.1.citus-1
- Official 11.1.1 release of Citus

* Fri Aug 19 2022 - Gurkan Indibay <gindibay@microsoft.com> 10.2.8.citus-1
- Official 10.2.8 release of Citus

* Fri Aug 19 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.6.citus-1
- Official 11.0.6 release of Citus

* Mon Aug 01 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.5.citus-1
- Official 11.0.5 release of Citus

* Wed Jul 13 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.4.citus-1
- Official 11.0.4 release of Citus

* Tue Jul 05 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.3.citus-1
- Official 11.0.3 release of Citus

* Thu Jun 16 2022 - Gurkan Indibay <gindibay@microsoft.com> 11.0.2.citus-1
- Official 11.0.2 release of Citus

* Thu Mar 17 2022 - Gurkan Indibay <gindibay@microsoft.com> 10.2.5.citus-1
- Official 10.2.5 release of Citus

* Tue Feb 01 2022 - Gurkan Indibay <gindibay@microsoft.com> 10.2.4.citus-1
- Official 10.2.4 release of Citus

* Tue Feb 01 2022 - Gurkan Indibay <gindibay@microsoft.com> 10.1.4.citus-1
- Official 10.1.4 release of Citus

* Mon Nov 29 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.2.3.citus-1
- Official 10.2.3 release of Citus

* Fri Nov 12 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.0.6.citus-1
- Official 10.0.6 release of Citus

* Mon Nov 08 2021 - Gurkan Indibay <gindibay@microsoft.com> 9.5.10.citus-1
- Official 9.5.10 release of Citus

* Thu Nov 04 2021 - Gurkan Indibay <gindibay@microsoft.com> 9.2.8.citus-1
- Official 9.2.8 release of Citus

* Wed Nov 03 2021 - Gurkan Indibay <gindibay@microsoft.com> 9.2.7.citus-1
- Official 9.2.7 release of Citus

* Thu Oct 14 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.2.2.citus-1
- Official 10.2.2 release of Citus

* Fri Sep 24 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.2.1.citus-1
- Official 10.2.1 release of Citus

* Fri Sep 17 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.1.3.citus-1
- Official 10.1.3 release of Citus

* Thu Sep 16 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.2.0.citus-1
- Official 10.2.0 release of Citus

* Tue Aug 17 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.1.2.citus-1
- Official 10.1.2 release of Citus

* Tue Aug 17 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.0.5.citus-1
- Official 10.0.5 release of Citus

* Tue Aug 17 2021 - Gurkan Indibay <gindibay@microsoft.com> 9.5.7.citus-1
- Official 9.5.7 release of Citus

* Wed Aug 11 2021 - Gurkan Indibay <gindibay@microsoft.com> 9.4.6.citus-1
- Official 9.4.6 release of Citus

* Fri Aug 06 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.1.1.citus-1
- Official 10.1.1 release of Citus

* Fri Jul 16 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.1.0.citus-1
- Official 10.1.0 release of Citus

* Fri Jul 16 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.0.4.citus-1
- Official 10.0.4 release of Citus

* Fri Jul 09 2021 - Gurkan <gindibay@microsoft.com> 9.5.6.citus-1
- Official 9.5.6 release of Citus

* Thu Jul 08 2021 - Gurkan <gindibay@microsoft.com> 9.4.5.citus-1
- Official 9.4.5 release of Citus

* Thu Mar 18 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.0.3.citus-1
- Official 10.0.3 release of Citus

* Thu Mar 4 2021 - Gurkan Indibay <gindibay@microsoft.com> 10.0.2.citus-1
- Official 10.0.2 release of Citus

* Wed Jan 27 2021 - gurkanindibay <gindibay@microsoft.com> 9.5.2.citus-1
- Official 9.5.2 release of Citus

* Tue Jan 5 2021 - gurkanindibay <gindibay@microsoft.com> 9.4.4.citus-1
- Official 9.4.4 release of Citus

* Wed Dec 2 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.5.1.citus-1
- Official 9.5.1 release of Citus

* Tue Nov 24 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.4.3.citus-1
- Official 9.4.3 release of Citus

* Wed Nov 11 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.5.0.citus-1
- Official 9.5.0 release of Citus

* Thu Oct 22 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.4.2.citus-1
- Official 9.4.2 release of Citus

* Wed Sep 30 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.4.1.citus-1
- Official 9.4.1 release of Citus

* Tue Jul 28 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.4.0.citus-1
- Official 9.4.0 release of Citus

* Mon Jul 27 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.3.5.citus-1
- Official 9.3.5 release of Citus

* Wed Jul 22 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.3.4.citus-1
- Official 9.3.4 release of Citus

* Mon Jul 13 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.3.3.citus-1
- Official 9.3.3 release of Citus

* Thu May 7 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.3.0.citus-1
- Update to Citus 9.3.0

* Tue Mar 31 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.2.4.citus-1
- Update to Citus 9.2.4

* Thu Mar 26 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.2.3.citus-1
- Update to Citus 9.2.3

* Fri Mar 6 2020 - Onur Tirtir <Onur.Tirtir@microsoft.com> 9.0.2.citus-1
- Update to Citus 9.0.2

* Fri Mar 6 2020 - Onur Tirtir <ontirtir@microsoft.com> 9.2.2.citus-1
- Update to Citus 9.2.2

* Fri Feb 14 2020 - Onur Tirtir <ontirtir@microsoft.com> 9.2.1.citus-1
- Update to Citus 9.2.1

* Mon Feb 10 2020 - Onur Tirtir <ontirtir@microsoft.com> 9.2.0.citus-1
- Update to Citus 9.2.0

* Wed Dec 18 2019 - Onur Tirtir <ontirtir@microsoft.com> 9.1.1.citus-1
- Update to Citus 9.1.1

* Thu Nov 28 2019 - Onur Tirtir <ontirtir@microsoft.com> 9.1.0.citus-1
- Update to Citus 9.1.0

* Wed Oct 30 2019 - Hanefi Onaldi <Hanefi.Onaldi@microsoft.com> 9.0.1.citus-1
- Update to Citus 9.0.1

* Thu Oct 10 2019 - Hanefi Onaldi <Hanefi.Onaldi@microsoft.com> 9.0.0.citus-1
- Update to Citus 9.0.0

* Fri Aug 9 2019 - Hanefi Onaldi <Hanefi.Onaldi@microsoft.com> 8.3.2.citus-1
- Update to Citus 8.3.2

* Mon Jul 29 2019 - Hanefi Onaldi <Hanefi.Onaldi@microsoft.com> 8.3.1.citus-1
- Update to Citus 8.3.1

* Wed Jul 10 2019 - Burak Velioglu <velioglub@citusdata.com> 8.3.0.citus-1
- Update to Citus 8.3.0

* Wed Jun 12 2019 - Burak Velioglu <velioglub@citusdata.com> 8.2.2.citus-1
- Update to Citus 8.2.2

* Wed Apr 3 2019 - Burak Velioglu <velioglub@citusdata.com> 8.2.1.citus-1
- Update to Citus 8.2.1

* Wed Apr 3 2019 - Burak Velioglu <velioglub@citusdata.com> 8.1.2.citus-1
- Update to Citus 8.1.2

* Thu Mar 28 2019 - Burak Velioglu <velioglub@citusdata.com> 8.2.0.citus-1
- Update to Citus 8.2.0

* Wed Jan 9 2019 - Burak Velioglu <velioglub@citusdata.com> 8.0.3.citus-1
- Update to Citus 8.0.3

* Mon Jan 7 2019 - Burak Velioglu <velioglub@citusdata.com> 8.1.1.citus-1
- Update to Citus 8.1.1

* Tue Dec 18 2018 - Burak Velioglu <velioglub@citusdata.com> 8.1.0.citus-1
- Update to Citus 8.1.0

* Thu Dec 13 2018 - Burak Velioglu <velioglub@citusdata.com> 8.0.2.citus-1
- Update to Citus 8.0.2

* Wed Dec 12 2018 - Burak Velioglu <velioglub@citusdata.com> 7.5.4.citus-1
- Update to Citus 7.5.4

* Wed Nov 28 2018 - Burak Velioglu <velioglub@citusdata.com> 8.0.1.citus-1
- Update to Citus 8.0.1

* Wed Nov 28 2018 - Burak Velioglu <velioglub@citusdata.com> 7.5.3.citus-1
- Update to Citus 7.5.3

* Wed Nov 14 2018 - Burak Velioglu <velioglub@citusdata.com> 7.5.2.citus-1
- Update to Citus 7.5.2

* Fri Nov 02 2018 - Burak Velioglu <velioglub@citusdata.com> 8.0.0.citus-1
- Update to Citus 8.0.0

* Wed Aug 29 2018 - Burak Velioglu <velioglub@citusdata.com> 7.5.1.citus-1
- Update to Citus 7.5.1

* Fri Jul 27 2018 - Mehmet Furkan Sahin <furkan@citusdata.com> 7.4.2.citus-1
- Update to Citus 7.4.2

* Wed Jul 25 2018 - Mehmet Furkan Sahin <furkan@citusdata.com> 7.5.0.citus-1
- Update to Citus 7.5.0

* Wed Jun 20 2018 - Burak Velioglu <velioglub@citusdata.com> 7.4.1.citus-1
- Update to Citus 7.4.1

* Thu May 17 2018 - Burak Velioglu <velioglub@citusdata.com> 7.2.2.citus-1
- Update to Citus 7.2.2

* Tue May 15 2018 - Burak Velioglu <velioglub@citusdata.com> 7.4.0.citus-1
- Update to Citus 7.4.0

* Thu Mar 15 2018 - Burak Velioglu <velioglub@citusdata.com> 7.3.0.citus-1
- Update to Citus 7.3.0

* Tue Feb 6 2018 - Burak Velioglu <velioglub@citusdata.com> 7.2.1.citus-1
- Update to Citus 7.2.1

* Tue Jan 16 2018 - Burak Velioglu <velioglub@citusdata.com> 7.2.0.citus-1
- Update to Citus 7.2.0

* Thu Jan 11 2018 - Burak Velioglu <velioglub@citusdata.com> 6.2.5.citus-1
- Update to Citus 6.2.5

* Fri Jan 05 2018 - Burak Velioglu <velioglub@citusdata.com> 7.1.2.citus-1
- Update to Citus 7.1.2

* Tue Dec 05 2017 - Burak Velioglu <velioglub@citusdata.com> 7.1.1.citus-1
- Update to Citus 7.1.1

* Wed Nov 15 2017 - Burak Velioglu <velioglub@citusdata.com> 7.1.0.citus-1
- Update to Citus 7.1.0

* Mon Oct 16 2017 - Burak Yucesoy <burak@citusdata.com> 7.0.3.citus-1
- Update to Citus 7.0.3

* Thu Sep 28 2017 - Burak Yucesoy <burak@citusdata.com> 7.0.2.citus-1
- Update to Citus 7.0.2

* Thu Sep 28 2017 - Burak Yucesoy <burak@citusdata.com> 6.2.4.citus-1
- Update to Citus 6.2.4

* Thu Sep 28 2017 - Burak Yucesoy <burak@citusdata.com> 6.1.3.citus-1
- Update to Citus 6.1.3

* Tue Sep 12 2017 - Burak Yucesoy <burak@citusdata.com> 7.0.1.citus-1
- Update to Citus 7.0.1

* Tue Aug 29 2017 - Burak Yucesoy <burak@citusdata.com> 7.0.0.citus-1
- Update to Citus 7.0.0

* Thu Jul 13 2017 - Burak Yucesoy <burak@citusdata.com> 6.2.3.citus-1
- Update to Citus 6.2.3

* Wed Jun 7 2017 - Burak Velioglu <velioglub@citusdata.com> 6.2.2.citus-1
- Update to Citus 6.2.2

* Wed Jun 7 2017 - Jason Petersen <jason@citusdata.com> 6.1.2.citus-1
- Update to Citus 6.1.2

* Wed May 24 2017 - Jason Petersen <jason@citusdata.com> 6.2.1.citus-1
- Update to Citus 6.2.1

* Tue May 16 2017 - Burak Yucesoy <burak@citusdata.com> 6.2.0.citus-1
- Update to Citus 6.2.0

* Fri May 5 2017 - Metin Doslu <metin@citusdata.com> 6.1.1.citus-1
- Update to Citus 6.1.1

* Thu Feb 9 2017 - Burak Yucesoy <burak@citusdata.com> 6.1.0.citus-1
- Update to Citus 6.1.0

* Wed Feb 8 2017 - Jason Petersen <jason@citusdata.com> 6.0.1.citus-2
- Transitional package to guide users to new package name

* Wed Nov 30 2016 - Burak Yucesoy <burak@citusdata.com> 6.0.1.citus-1
- Update to Citus 6.0.1

* Tue Nov 8 2016 - Jason Petersen <jason@citusdata.com> 6.0.0.citus-1
- Update to Citus 6.0.0

* Tue Nov 8 2016 - Jason Petersen <jason@citusdata.com> 5.2.2.citus-1
- Update to Citus 5.2.2

* Tue Sep 6 2016 - Jason Petersen <jason@citusdata.com> 5.2.1.citus-1
- Update to Citus 5.2.1

* Wed Aug 17 2016 - Jason Petersen <jason@citusdata.com> 5.2.0.citus-1
- Update to Citus 5.2.0

* Mon Aug 1 2016 - Jason Petersen <jason@citusdata.com> 5.2.0-0.1.rc.1
- Release candidate for 5.2

* Fri Jun 17 2016 - Jason Petersen <jason@citusdata.com> 5.1.1-1
- Update to Citus 5.1.1

* Tue May 17 2016 - Jason Petersen <jason@citusdata.com> 5.1.0-1
- Update to Citus 5.1.0

* Mon May 16 2016 - Jason Petersen <jason@citusdata.com> 5.1.0-0.2.rc.2
- Fix EXPLAIN output when FORMAT JSON in use

* Wed May 4 2016 - Jason Petersen <jason@citusdata.com> 5.1.0-0.1.rc.1
- Release candidate for 5.1

* Fri Apr 15 2016 - Jason Petersen <jason@citusdata.com> 5.0.1-1
- Fixes issues on 32-bit systems

* Fri Mar 25 2016 - Devrim Gündüz <devrim@gunduz.org> 5.0.0-1
- Initial RPM packaging for PostgreSQL RPM Repository,
  based on the spec file of Jason Petersen @ Citus.