{{/*
Kubernetes Helm Chart — 模板助手
AI Cost Control Expert v2.0
*/}}

{{/* 通用标签 */}}
{{- define "cost-control.labels" -}}
app.kubernetes.io/name: {{ include "cost-control.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ include "cost-control.chart" . }}
app: cost-control
{{- end }}

{{/* 选择器标签 */}}
{{- define "cost-control.selectorLabels" -}}
app.kubernetes.io/name: {{ include "cost-control.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/* Chart 名 */}}
{{- define "cost-control.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{/* Chart 全名 */}}
{{- define "cost-control.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- if contains $name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}
{{- end }}

{{/* Chart 版本 */}}
{{- define "cost-control.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end }}

{{/* 镜像拉取策略 */}}
{{- define "cost-control.imagePullPolicy" -}}
{{- default "IfNotPresent" .Values.global.imagePullPolicy -}}
{{- end }}

{{/* 容器资源限制 */}}
{{- define "cost-control.resources" -}}
{{- toYaml . | nindent 10 -}}
{{- end }}
