from __future__ import annotations

from typing import Tuple

from agent_system.models import EntityModel


class RepositoryWorker:
    def __init__(self, base_package: str) -> None:
        self.base_package = base_package

    def build_repository_artifact(self, target: str, entity: EntityModel) -> Tuple[str, str]:
        """生成 Spring Data JPA Repository 接口"""
        # 查找 ID 字段类型
        id_type = entity.attributes.get("id", "Long")
        
        # 查找 status 字段类型（如果有）
        status_type = entity.attributes.get("status")

        methods = []
        if status_type:
            methods.append(f"    List<{target}> findByStatus({status_type} status);")
            
        methods_str = "\n".join(methods) if methods else ""

        imports = [
            f"import {self.base_package}.domain.{target};",
            "import org.springframework.data.jpa.repository.JpaRepository;",
            "import org.springframework.stereotype.Repository;"
        ]
        
        if status_type:
            imports.append(f"import {self.base_package}.domain.{status_type};")
            imports.append("import java.util.List;")

        imports_str = "\n".join(sorted(set(imports)))

        content = f"""package {self.base_package}.repository;

{imports_str}

@Repository
public interface {target}Repository extends JpaRepository<{target}, {id_type}> {{
{methods_str}
}}
"""
        return f"repository/{target}Repository.java", content
