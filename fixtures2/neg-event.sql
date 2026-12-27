USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test');
DELIMITER ;;
CREATE EVENT `e` ON SCHEDULE EVERY 1 DAY DO DELETE FROM `t`;;
DELIMITER ;
