
# XS 单元验证归档

[index.tsv](index.tsv) 按模块记录来源任务和归档时的流程状态。项目路径从仓库根目录起算，目录名沿用对应 testbench。AMOALU 和 ExceptionInfoGen 为独立评审对象，没有注册为 suite DUT。

60 份工程中有 59 份流程结束。LsqWrapper 保留续跑任务在 stage_index 35 的阶段性成果。流程结束不代表测试全通过，具体结果见各工程的 `docs/delivery-summary.json` 和 `docs/bugs/`。

Git 保存测试代码、验证环境、规格、交付摘要和缺陷记录。完整运行目录、编译产物、波形、覆盖率原始数据和临时探查文件留在本地。证据中的绝对路径指向原始运行环境，独立检出后需要重新准备 DUT 和依赖。归档不参与原有 suite 的测试收集。
