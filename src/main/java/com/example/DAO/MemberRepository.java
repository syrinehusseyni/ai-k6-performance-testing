
package com.example.DAO;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import com.example.entities.Member;

public interface MemberRepository extends JpaRepository<Member, Long> {

    Member findByCin(String cin);

    List<Member> findByNomStartingWith(String caractere);

    Member findByEmail(String email);

    boolean existsByCin(String cin);

    boolean existsByEmail(String email);

    boolean existsByCinAndIdNot(String cin, Long id);

    boolean existsByEmailAndIdNot(String email, Long id);
}
