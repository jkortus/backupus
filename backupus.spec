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
Source4:        zabbix
Source5:        backupus-generator.sh

BuildArch:      noarch
Requires:       python3 >= 3.11

%description
Modular python backup script for keeping regular backups with defined
retention schedule.

%package zabbix
Summary: Support for zabbix agentd monitoring
Requires: %{name} = %{version}-%{release}

%description zabbix
Support for zabbix agentd monitoring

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
install -D -m 0644 %{SOURCE4}/backupus.conf %{buildroot}%{_sysconfdir}/zabbix_agentd.conf.d/backupus.conf
install -D -m 0644 %{SOURCE4}/zabbix-backupus %{buildroot}%{_sysconfdir}/sudoers.d/zabbix-backupus
install -D -m 0644 %{SOURCE4}/backupus-zabbix-template.yaml %{buildroot}%{_docdir}/backupus/backupus-zabbix-template.yaml
install -D -m 0755 %{SOURCE5} %{buildroot}%{_systemdgeneratordir}/backupus-generator.sh

%files
%{_bindir}/backupus
%doc %{_docdir}/backupus/config-example.toml
%dir %{_sysconfdir}/backupus.d
%{_unitdir}/backupus.service
%{_unitdir}/backupus.timer
%{_systemdgeneratordir}/backupus-generator.sh

%files zabbix
%{_sysconfdir}/zabbix_agentd.conf.d/backupus.conf
%{_sysconfdir}/sudoers.d/zabbix-backupus
%{_docdir}/backupus/backupus-zabbix-template.yaml


%post zabbix
if [ $1 -eq 1 ]; then
    echo "Remember to enable sudo for zabbix for this package to work: setsebool -P zabbix_run_sudo 1" >&2
    echo "Sudoers config drop-in installed in sudoers.d!" >&2
fi

%changelog
* Fri Feb 13 2026 jk <jk@spasitel.com> - 1.0-1
- Initial package

