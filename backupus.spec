Name:           backupus
Version:        1.0
Release:        %{dist}
Summary:        Python backup script

License:        GPLv3+
URL:            https://github.com/jkortus/backupus
Source0:        backupus.py
Source1:        config-example.toml
Source2:        backupus.service
Source3:        backupus.timer

BuildArch:      noarch
Requires:       python3 >= 3.11

%description
Modular python backup script for keeping regular backups with defined
retention schedule.

%prep
# Nothing to prep

%build
# Nothing to build

%install
rm -rf %{buildroot}

# Create target directory
mkdir -p %{buildroot}/usr/bin

# Install script
install -D -m 0755 %{SOURCE0} %{buildroot}%{_bindir}/backupus
install -dm0755 %{buildroot}%{_sysconfdir}/backupus.d
install -dm0755 %{buildroot}%{_docdir}/backupus
install -Dm0644 %{SOURCE1} %{buildroot}%{_docdir}/backupus/
install -D -m 0644 %{SOURCE2} %{buildroot}%{_unitdir}/backupus.service
install -D -m 0644 %{SOURCE3} %{buildroot}%{_unitdir}/backupus.timer

%files
%{_bindir}/backupus
%doc %{_docdir}/backupus/config-example.toml
%dir %{_sysconfdir}/backupus.d
%{_unitdir}/backupus.service
%{_unitdir}/backupus.timer

%changelog
* Fri Feb 13 2026 jk <jk@spasitel.com> - 1.0-1
- Initial package

